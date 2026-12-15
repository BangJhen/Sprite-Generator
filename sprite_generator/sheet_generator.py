"""API client for generating 4x2 sprite sheets via FLUX.1 Kontext (fal.ai) or Gemini Image."""

from __future__ import annotations

import base64
import json
import os
import re
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

from .sheet_slicer import slice_sprite_sheet


def load_dotenv(env_path: Path | None = None) -> None:
    """Populate os.environ from a local .env file without overriding existing vars."""
    path = env_path or Path(".env")
    if not path.exists():
        return
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


def _adapt_action_for_frame_count(action: str, total: int) -> str:
    """Scale 8-frame preset references (e.g. '8-frame', 'Frame 7-8') to the target frame count."""
    if total == 8:
        return action
    # Avoid double-scaling if the frontend already adapted the prompt to 12/16 frames.
    if re.search(rf"\b{total}-frame\b|\b{total}\s+frames\b", action, flags=re.IGNORECASE):
        return action
    if any(int(m.group(1)) > 8 for m in re.finditer(r"\bFrame\s+(\d+)", action, flags=re.IGNORECASE)):
        return action
    scale = total / 8.0
    text = re.sub(r"\b8-frame\b", f"{total}-frame", action, flags=re.IGNORECASE)
    text = re.sub(r"\b8 frames\b", f"{total} frames", text, flags=re.IGNORECASE)

    def _map_num(n: int) -> int:
        if n <= 1:
            return 1
        if n >= 8:
            return total
        return max(1, min(total, round((n - 1) * (total - 1) / 7) + 1))

    def _repl(match: re.Match[str]) -> str:
        a = int(match.group(1))
        b_raw = match.group(2)
        if a > 8:
            return match.group(0)
        ma = _map_num(a)
        if b_raw is not None:
            b = int(b_raw)
            mb = _map_num(b)
            return f"Frame {ma}-{max(ma, mb)}"
        return f"Frame {ma}"

    _ = scale
    return re.sub(r"\bFrame\s+(\d+)(?:\s*[-–]\s*(\d+))?", _repl, text, flags=re.IGNORECASE)


def build_sprite_sheet_prompt(
    action: str,
    *,
    cols: int = 4,
    rows: int = 2,
    facing: str = "right",
    pixel_art: bool = True,
    body_type: str = "auto",
) -> str:
    """Build a structured grid sprite-sheet prompt from a short user action description."""
    total = cols * rows
    adapted_action = _adapt_action_for_frame_count(action, total)
    style = "16-bit crisp pixel art" if pixel_art else "clean 2D game illustration"
    if body_type == "non_humanoid":
        anatomy_rule = (
            "CRITICAL ANATOMY LOCK: This is a NON-HUMANOID character (not human-shaped). "
            "Do NOT anthropomorphize it and NEVER invent or add human legs, feet, knees, arms, "
            "hands, fingers, neck, torso, or hair that are not in the reference image. "
            "Animate ONLY the exact body shape, appendages, floating/hover/thruster elements, "
            "and facial/screen expressions present in the reference using squash-and-stretch, "
            "tilt, bounce, bobbing, and silhouette motion."
        )
    else:
        anatomy_rule = (
            "Anatomy rule: strictly preserve the character's exact silhouette and body structure "
            "from the reference image; NEVER add missing limbs or human parts (legs, feet, arms, "
            "neck, hair) if the reference does not have them."
        )
    completeness_rule = (
        f"CRITICAL GRID COMPLETENESS: All {total} cells (Frame 1 through Frame {total}) MUST contain "
        f"the full character smoothly interpolated across the entire {cols}x{rows} grid — NEVER leave "
        f"any trailing or middle cell blank or empty."
        if total > 8
        else ""
    )
    has_companion = bool(re.search(r"\b(pet|companion|familiar|creature)\b", action, flags=re.IGNORECASE))
    if has_companion:
        if facing == "right":
            companion_rule = (
                f"COMPANION SPATIAL LOCK: In EVERY SINGLE CELL (Frame 1 through Frame {total}), "
                f"the pet/companion MUST stay strictly on the LEFT side (trailing behind the character's back); "
                f"NEVER move, flip, or place the pet in front (on the right) of the character in any row or frame."
            )
        elif facing == "left":
            companion_rule = (
                f"COMPANION SPATIAL LOCK: In EVERY SINGLE CELL (Frame 1 through Frame {total}), "
                f"the pet/companion MUST stay strictly on the RIGHT side (trailing behind the character's back); "
                f"NEVER move, flip, or place the pet in front (on the left) of the character in any row or frame."
            )
        else:
            companion_rule = (
                f"COMPANION SPATIAL LOCK: In EVERY SINGLE CELL (Frame 1 through Frame {total}), "
                f"keep the pet/companion on the exact same side of the character as in the reference image; "
                f"NEVER swap sides between frames or rows."
            )
    else:
        companion_rule = ""
    is_defeat = bool(re.search(r"\b(defeat|knock[- ]?out|ko|collapse|die|death)\b", action, flags=re.IGNORECASE))
    loop_return_rule = (
        ""
        if is_defeat
        else (
            f"LOOP & RETURN RULE: Frame 1 MUST start from the exact neutral/idle stance and relative "
            f"layout of the reference image, and the final frame (Frame {total}) MUST smoothly return "
            f"the character (and any pet/companion or weapon) back to that exact starting neutral/idle "
            f"pose and position so it transitions back to idle seamlessly without snapping."
        )
    )
    return (
        f"Using this exact character design, palette, and proportions, generate a "
        f"{cols}-column by {rows}-row ({total} frames total) {style} sprite sheet "
        f"showing the character performing: {adapted_action}, facing {facing}. "
        f"{anatomy_rule} "
        f"{companion_rule} "
        f"{loop_return_rule} "
        f"{completeness_rule} "
        f"Layout rules: {cols} columns x {rows} rows of evenly spaced frames reading left-to-right, "
        f"top-to-bottom; pure solid white background (#FFFFFF); scale the character to ~65-70% of each "
        f"cell height so wide weapons, full slash arcs, and motion trails render 100% complete and unclipped "
        f"inside their own cell with generous empty white margin between adjacent frames; no grid lines, "
        f"no box borders, no numbers, no text labels, no ground shadow."
    )


def _image_to_base64(image_path: Path, max_dim: int = 512) -> tuple[str, str]:
    """Encode reference image to base64, downscaling oversized inputs to save bandwidth/tokens."""
    from io import BytesIO
    from PIL import Image

    with Image.open(image_path) as im:
        if max(im.width, im.height) > max_dim:
            scale = max_dim / max(im.width, im.height)
            new_size = (max(1, round(im.width * scale)), max(1, round(im.height * scale)))
            resized = im.resize(new_size, Image.Resampling.NEAREST)
            buf = BytesIO()
            resized.save(buf, format="PNG", optimize=True)
            return base64.b64encode(buf.getvalue()).decode("ascii"), "image/png"

    raw = image_path.read_bytes()
    suffix = image_path.suffix.lower()
    mime = "image/jpeg" if suffix in (".jpg", ".jpeg") else "image/png"
    return base64.b64encode(raw).decode("ascii"), mime


def _post_json(url: str, payload: dict[str, Any], headers: dict[str, str], timeout: int = 120) -> dict[str, Any]:
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=data,
        headers={"Content-Type": "application/json", "User-Agent": "sprite-generator/1.0", **headers},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as err:
        detail = err.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"HTTP {err.code} from {url}: {detail}") from err


def _resolve_together_dimensions(model: str, cols: int = 4, rows: int = 2) -> tuple[int, int]:
    """Return model- and grid-appropriate dimensions within Together AI's pixel bounds [921600, 16777216]."""
    m_low = model.lower()
    if "flash-image" in m_low or "gemini" in m_low:
        return (1264, 848)
    if "gpt-image" in m_low:
        return (1536, 1024)
    if "wan" in m_low:
        return (1792, 896)
    if rows >= 4:
        return (1024, 1024)
    if rows == 3:
        return (1280, 960)
    return (1408, 704)


def generate_via_together(
    image_path: Path,
    prompt: str,
    out_raw_path: Path,
    *,
    model: str = "black-forest-labs/FLUX.2-dev",
    width: int | None = None,
    height: int | None = None,
    cols: int = 4,
    rows: int = 2,
) -> Path:
    """Call Together AI image generation/editing endpoint and save the PNG."""
    load_dotenv()
    api_key = os.environ.get("TOGETHER_API_KEY")
    if not api_key:
        raise RuntimeError("TOGETHER_API_KEY tidak ditemukan. Set TOGETHER_API_KEY di environment atau .env.")
    if width is None or height is None:
        width, height = _resolve_together_dimensions(model, cols=cols, rows=rows)
    b64, mime = _image_to_base64(image_path)
    data_uri = f"data:{mime};base64,{b64}"
    payload: dict[str, Any] = {
        "model": model,
        "prompt": prompt,
        "width": width,
        "height": height,
        "response_format": "b64_json",
    }
    if "kontext" in model.lower():
        payload["image_url"] = data_uri
    else:
        payload["reference_images"] = [data_uri]

    resp = _post_json(
        "https://api.together.xyz/v1/images/generations",
        payload,
        headers={"Authorization": f"Bearer {api_key}"},
    )
    item = resp["data"][0]
    out_raw_path.parent.mkdir(parents=True, exist_ok=True)
    if item.get("b64_json"):
        out_raw_path.write_bytes(base64.b64decode(item["b64_json"]))
    elif item.get("url"):
        req = urllib.request.Request(item["url"], headers={"User-Agent": "sprite-generator/1.0"})
        with urllib.request.urlopen(req, timeout=120) as dl:
            out_raw_path.write_bytes(dl.read())
    else:
        raise RuntimeError("Together AI tidak mengembalikan b64_json atau url.")
    return out_raw_path


def generate_via_flux_kontext(
    image_path: Path,
    prompt: str,
    out_raw_path: Path,
    *,
    model: str = "fal-ai/flux-pro/kontext",
) -> Path:
    """Call fal.ai FLUX.1 Kontext endpoint and save the generated sprite sheet PNG."""
    load_dotenv()
    api_key = os.environ.get("FAL_KEY")
    if not api_key:
        raise RuntimeError("FAL_KEY tidak ditemukan. Set FAL_KEY di environment atau file .env.")
    b64, mime = _image_to_base64(image_path)
    resp = _post_json(
        f"https://fal.run/{model}",
        {"prompt": prompt, "image_url": f"data:{mime};base64,{b64}", "output_format": "png"},
        headers={"Authorization": f"Key {api_key}"},
    )
    img_url = resp["images"][0]["url"]
    out_raw_path.parent.mkdir(parents=True, exist_ok=True)
    with urllib.request.urlopen(img_url, timeout=120) as dl:
        out_raw_path.write_bytes(dl.read())
    return out_raw_path


def generate_via_gemini(
    image_path: Path,
    prompt: str,
    out_raw_path: Path,
    *,
    model: str = "gemini-2.5-flash-image",
) -> Path:
    """Call Google Gemini Image API and save the generated sprite sheet PNG."""
    load_dotenv()
    api_key = os.environ.get("GEMINI_API_KEY")
    if not api_key:
        raise RuntimeError("GEMINI_API_KEY tidak ditemukan. Set GEMINI_API_KEY di environment atau file .env.")
    b64, mime = _image_to_base64(image_path)
    resp = _post_json(
        f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={api_key}",
        {
            "contents": [{
                "parts": [
                    {"inline_data": {"mime_type": mime, "data": b64}},
                    {"text": prompt},
                ]
            }],
            "generationConfig": {"responseModalities": ["IMAGE"]},
        },
        headers={},
    )
    for part in resp["candidates"][0]["content"]["parts"]:
        inline = part.get("inlineData") or part.get("inline_data")
        if inline and "data" in inline:
            out_raw_path.parent.mkdir(parents=True, exist_ok=True)
            out_raw_path.write_bytes(base64.b64decode(inline["data"]))
            return out_raw_path
    raise RuntimeError("Gemini API tidak mengembalikan data gambar.")


def generate_and_slice_sprite_sheet(
    image_path: Path,
    action: str,
    output_dir: Path,
    *,
    provider: str = "together",
    model: str | None = None,
    cols: int = 4,
    rows: int = 2,
    facing: str = "right",
    label: str = "anim",
    fps: int = 10,
    pixel_art: bool = True,
    body_type: str = "auto",
) -> dict[str, Any]:
    """Generate a sprite sheet via API (Together AI, FLUX.1 Kontext, or Gemini) and slice it locally."""
    prompt = build_sprite_sheet_prompt(
        action,
        cols=cols,
        rows=rows,
        facing=facing,
        pixel_art=pixel_art,
        body_type=body_type,
    )
    raw_path = output_dir / "raw_sheet.png"
    if provider == "together":
        generate_via_together(
            image_path,
            prompt,
            raw_path,
            model=model or "black-forest-labs/FLUX.2-dev",
            cols=cols,
            rows=rows,
        )
    elif provider == "flux":
        generate_via_flux_kontext(image_path, prompt, raw_path, model=model or "fal-ai/flux-pro/kontext")
    elif provider == "gemini":
        generate_via_gemini(image_path, prompt, raw_path, model=model or "gemini-2.5-flash-image")
    else:
        raise ValueError(f"Unsupported provider: {provider} (choose 'together', 'flux', or 'gemini')")

    sliced = slice_sprite_sheet(raw_path, output_dir, cols=cols, rows=rows, label=label, fps=fps)
    return {"raw_sheet": str(raw_path), "prompt": prompt, **sliced}
