"""Application settings, paths, model catalog, and animation presets."""

from __future__ import annotations

import os
import sys
from pathlib import Path
from typing import Any


PROJECT_ROOT = Path(__file__).resolve().parents[2]
ENV_FILE = PROJECT_ROOT / ".env"
STUDIO_OUTPUT_DIR = PROJECT_ROOT / "output" / "studio_jobs"
HISTORY_DB_PATH = STUDIO_OUTPUT_DIR / "history.db"

if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from sprite_generator.sheet_generator import load_dotenv

ALLOWED_ORIGINS = [
    "http://localhost:3000",
    "http://127.0.0.1:3000",
]

ALLOWED_ORIGIN_REGEX = r"^https?://(localhost|127\.0\.0\.1)(:\d+)?$"

ALLOWED_IMAGE_EXTENSIONS = (".png", ".jpg", ".jpeg", ".webp")

FRAME_GRID_MAP: dict[int, tuple[int, int]] = {
    8: (4, 2),
    12: (4, 3),
    16: (4, 4),
}

MODEL_CATALOG: list[dict[str, Any]] = [
    {
        "id": "google/flash-image-2.5",
        "label": "Gemini 2.5 Flash Image",
        "provider": "together",
        "cost_usd": 0.039,
        "recommended": True,
        "note": "Best balance of cost and 8-frame consistency",
    },
    {
        "id": "google/flash-image-3.1",
        "label": "Gemini 3.1 Flash Image",
        "provider": "together",
        "cost_usd": 0.047,
        "recommended": False,
        "note": "Highest detail and expressive pixel arcs",
    },
    {
        "id": "openai/gpt-image-2",
        "label": "GPT Image 2",
        "provider": "together",
        "cost_usd": 0.053,
        "recommended": False,
        "note": "Strong frame-by-frame pose adherence",
    },
    {
        "id": "ByteDance-Seed/Seedream-4.0",
        "label": "Seedream 4.0",
        "provider": "together",
        "cost_usd": 0.030,
        "recommended": False,
        "note": "Lower cost, crisp pixel style",
    },
    {
        "id": "black-forest-labs/FLUX.2-dev",
        "label": "FLUX.2 Dev",
        "provider": "together",
        "cost_usd": 0.015,
        "recommended": False,
        "note": "Cheapest draft model",
    },
]

ANIMATION_PRESETS: list[dict[str, Any]] = [
    # --- General templates (work for any 2D character without weapons) ---
    {
        "id": "idle",
        "label": "Idle",
        "category": "general",
        "requires": None,
        "prompt": (
            "subtle 8-frame breathing idle animation loop: Frame 1-2 neutral relaxed stance, "
            "Frame 3-4 gentle chest rise and shoulder lift inhale, Frame 5-6 soft exhale settle "
            "with slight hair or cloth sway, Frame 7-8 smooth return to neutral stance, feet planted steadily"
        ),
    },
    {
        "id": "walk",
        "label": "Walk",
        "category": "general",
        "requires": None,
        "prompt": (
            "smooth 8-frame casual side-view walking cycle: Frame 1 right foot forward heel strike, "
            "Frame 2 down weight shift, Frame 3 passing leg stride, Frame 4 push-off high point, "
            "Frame 5 left foot forward heel strike, Frame 6 down weight shift, "
            "Frame 7 passing leg stride, Frame 8 push-off back to loop"
        ),
    },
    {
        "id": "run",
        "label": "Run",
        "category": "general",
        "requires": None,
        "prompt": (
            "energetic 8-frame side-view running cycle with forward torso lean: "
            "Frame 1 left leg forward stride, Frame 2 down squash, Frame 3 passing stride, "
            "Frame 4 airborne push-off, Frame 5 right leg forward stride, Frame 6 down squash, "
            "Frame 7 passing stride, Frame 8 airborne push-off"
        ),
    },
    {
        "id": "jump",
        "label": "Jump",
        "category": "general",
        "requires": None,
        "prompt": (
            "8-frame side-view jump sequence: Frame 1 standing ready, "
            "Frame 2 deep crouch anticipation, Frame 3 upward launch stretch, "
            "Frame 4-5 high airborne jump apex with knees tucked, Frame 6 descending pose, "
            "Frame 7 landing squash absorb, Frame 8 recover standing"
        ),
    },
    {
        "id": "dash",
        "label": "Dash",
        "category": "general",
        "requires": None,
        "prompt": (
            "8-frame fast forward dash and evade burst: Frame 1 ready stance, "
            "Frame 2 low forward lean anticipation, Frame 3-5 rapid horizontal burst dash "
            "with limbs swept back and subtle pixel motion streaks, Frame 6-7 skid brake, "
            "Frame 8 recover upright stance"
        ),
    },
    {
        "id": "crouch",
        "label": "Crouch",
        "category": "general",
        "requires": None,
        "prompt": (
            "8-frame crouch and duck animation: Frame 1 standing upright, "
            "Frame 2 knees bending downward, Frame 3-6 low compact crouched stance holding balance, "
            "Frame 7 rising upward, Frame 8 return to standing upright"
        ),
    },
    {
        "id": "punch",
        "label": "Punch",
        "category": "general",
        "requires": None,
        "prompt": (
            "8-frame unarmed melee punch attack: Frame 1 fighting stance, "
            "Frame 2 rear fist wind-up twist, Frame 3-5 explosive forward lunge punch "
            "with full arm extension, Frame 6 follow-through, Frame 7-8 pull back to fighting stance"
        ),
    },
    {
        "id": "kick",
        "label": "Kick",
        "category": "general",
        "requires": None,
        "prompt": (
            "8-frame unarmed high front kick: Frame 1 ready stance, "
            "Frame 2 pivot and chamber knee high, Frame 3-5 crisp extended kick strike forward "
            "with arms balanced, Frame 6 retract knee, Frame 7-8 plant foot back to ready stance"
        ),
    },
    {
        "id": "block",
        "label": "Block",
        "category": "general",
        "requires": None,
        "prompt": (
            "8-frame defensive guard and brace animation: Frame 1 neutral stance, "
            "Frame 2 raise forearms across chest and lower center of gravity, "
            "Frame 3-6 firm braced guard absorbing slight impact recoil, "
            "Frame 7-8 lower arms back to neutral stance"
        ),
    },
    {
        "id": "hurt",
        "label": "Hurt",
        "category": "general",
        "requires": None,
        "prompt": (
            "8-frame hit reaction and knockback stagger: Frame 1 neutral stance, "
            "Frame 2-3 sharp recoil leaning backward with head snapped back, "
            "Frame 4-5 stumbling step back off-balance, Frame 6 catching footing, "
            "Frame 7-8 steady recovery back to ready stance"
        ),
    },
    {
        "id": "defeat",
        "label": "Defeat / KO",
        "category": "general",
        "requires": None,
        "prompt": (
            "8-frame knock-out collapse animation: Frame 1 staggered stance, "
            "Frame 2-3 losing balance falling backward, Frame 4-5 dropping to knees and side, "
            "Frame 6-8 lying defeated flat on the ground"
        ),
    },
    {
        "id": "victory",
        "label": "Victory",
        "category": "general",
        "requires": None,
        "prompt": (
            "8-frame cheerful victory celebration: Frame 1 standing stance, "
            "Frame 2 small anticipation crouch, Frame 3-4 joyful small hop raising both arms upward, "
            "Frame 5-6 landing with triumphant fist pump, Frame 7-8 proud confident pose"
        ),
    },
    # --- Non-humanoid templates (bots, slimes, pets, floating creatures — zero human limb mentions) ---
    {
        "id": "nh_idle",
        "label": "Hover / Float",
        "category": "non_humanoid",
        "requires": None,
        "prompt": (
            "8-frame gentle floating or breathing idle loop for a non-humanoid character: "
            "Frame 1-2 neutral base pose, Frame 3-4 smooth upward bob with slight joyful expression blink "
            "and subtle thruster or glow pulse, Frame 5-6 gentle downward settle with soft squash, "
            "Frame 7-8 smooth return to neutral pose"
        ),
    },
    {
        "id": "nh_move",
        "label": "Glide / Bounce",
        "category": "non_humanoid",
        "requires": None,
        "prompt": (
            "8-frame forward travel cycle for a non-humanoid character: "
            "Frame 1-2 lean forward with soft squash anticipation, Frame 3-4 energetic forward glide or hop "
            "tilted ahead with trailing glow or motion accent, Frame 5-6 peak momentum bob, "
            "Frame 7-8 cushioned settle preparing for next cycle"
        ),
    },
    {
        "id": "nh_hop",
        "label": "Hop / Boost",
        "category": "non_humanoid",
        "requires": None,
        "prompt": (
            "8-frame upward jump or boost sequence for a non-humanoid character: "
            "Frame 1 neutral pose, Frame 2 compressed squash anticipation, Frame 3-4 rapid upward stretch "
            "and boost into air, Frame 5-6 hovering at peak apex with lively tilt, "
            "Frame 7 downward descent, Frame 8 bouncy cushion settle back to neutral"
        ),
    },
    {
        "id": "nh_dash",
        "label": "Zip Dash",
        "category": "non_humanoid",
        "requires": None,
        "prompt": (
            "8-frame rapid forward zip dash for a non-humanoid character: "
            "Frame 1 neutral pose, Frame 2 tight backward pull squash, Frame 3-5 sleek stretched forward burst "
            "with bright pixel speed streaks, Frame 6-7 abrupt stop tilt recoil, "
            "Frame 8 smooth recovery to neutral pose"
        ),
    },
    {
        "id": "nh_pulse",
        "label": "Pulse / Tackle",
        "category": "non_humanoid",
        "requires": None,
        "prompt": (
            "8-frame signature attack or energy pulse for a non-humanoid character: "
            "Frame 1 ready pose, Frame 2-3 compressed charge-up with glowing pixel aura, "
            "Frame 4-6 lunging forward strike or bright energy burst discharge, "
            "Frame 7-8 recoil settle back to ready pose"
        ),
    },
    {
        "id": "nh_guard",
        "label": "Guard / Shield",
        "category": "non_humanoid",
        "requires": None,
        "prompt": (
            "8-frame defensive brace for a non-humanoid character: "
            "Frame 1 neutral pose, Frame 2 tuck inward tightly into compact protective silhouette, "
            "Frame 3-6 braced shimmer shield glow absorbing slight knock tremor, "
            "Frame 7-8 relax and expand back to neutral pose"
        ),
    },
    {
        "id": "nh_hurt",
        "label": "Wobble Hurt",
        "category": "non_humanoid",
        "requires": None,
        "prompt": (
            "8-frame hit reaction for a non-humanoid character: "
            "Frame 1 neutral pose, Frame 2-3 sharp backward knock tilt with dizzy or shocked expression, "
            "Frame 4-5 unsteady side-to-side wobble and squash, "
            "Frame 6-8 shake off recoil and stabilize back to neutral pose"
        ),
    },
    {
        "id": "nh_celebrate",
        "label": "Happy / Cheer",
        "category": "non_humanoid",
        "requires": None,
        "prompt": (
            "8-frame joyful celebration for a non-humanoid character: "
            "Frame 1 happy neutral pose, Frame 2 playful squash anticipation, "
            "Frame 3-5 excited upward hop and happy tilt with expressive cheerful face and sparkle accents, "
            "Frame 6-7 bouncy joyful settle, Frame 8 proud beaming pose"
        ),
    },
    # --- Weapon / Gear templates (require matching asset on character) ---
    {
        "id": "sword_slash",
        "label": "Sword slash",
        "category": "weapon",
        "requires": "Character holding a sword or melee weapon",
        "prompt": (
            "Frame 1 ready stance with sword, Frame 2-3 draw sword overhead wind-up, "
            "Frame 4-6 dynamic forward lunge sword slash with bright pixel slash arc, "
            "Frame 7-8 recovery back to ready stance"
        ),
    },
    {
        "id": "rifle_shoot",
        "label": "Rifle shoot",
        "category": "weapon",
        "requires": "Character holding a rifle, pistol, or firearm",
        "prompt": (
            "Frame 1 ready stance holding firearm, Frame 2-3 aiming weapon forward, "
            "Frame 4-6 firing muzzle flash bursts with slight shoulder recoil, "
            "Frame 7-8 recoil recovery back to ready stance"
        ),
    },
    {
        "id": "bow_shot",
        "label": "Bow shot",
        "category": "weapon",
        "requires": "Character holding a bow",
        "prompt": (
            "Frame 1 ready archer stance, Frame 2-3 nocking arrow and pulling bowstring back taut, "
            "Frame 4 full draw aim, Frame 5-6 releasing arrow with crisp bow snap follow-through, "
            "Frame 7-8 relaxing bow back to ready stance"
        ),
    },
    {
        "id": "magic_cast",
        "label": "Magic cast",
        "category": "weapon",
        "requires": "Character with a magic staff, wand, or spellcaster gear",
        "prompt": (
            "Frame 1 ready caster stance, Frame 2-3 raising staff or hands gathering glowing pixel energy, "
            "Frame 4-6 thrusting forward unleashing bright magic spell burst, "
            "Frame 7-8 aura fading back to ready stance"
        ),
    },
]


def refresh_env() -> None:
    """Load environment variables from project .env file."""
    load_dotenv(ENV_FILE)


def get_model_cost(model_id: str) -> float:
    """Return estimated USD cost per 4x2 sheet generation for the given model ID."""
    for item in MODEL_CATALOG:
        if item["id"] == model_id:
            return float(item["cost_usd"])
    return 0.039


def get_provider_status() -> dict[str, bool]:
    """Check which remote image generation providers have API keys configured."""
    refresh_env()
    return {
        "together_configured": bool(os.environ.get("TOGETHER_API_KEY")),
        "gemini_configured": bool(os.environ.get("GEMINI_API_KEY")),
        "fal_configured": bool(os.environ.get("FAL_KEY")),
    }
