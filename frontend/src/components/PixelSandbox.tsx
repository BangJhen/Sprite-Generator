"use client";

import { useEffect, useMemo, useRef, useState } from "react";
import { useStudio } from "@/components/StudioProvider";
import { assetUrl, type GenerateResult } from "@/lib/api";

type ActionSlot = "idle" | "walk" | "jump" | "attack" | "defense";

const SLOTS: { id: ActionSlot; label: string; keyHint: string }[] = [
  { id: "idle", label: "Idle", keyHint: "Stand" },
  { id: "walk", label: "Walk / Run", keyHint: "A / D" },
  { id: "jump", label: "Jump", keyHint: "Space" },
  { id: "attack", label: "Attack", keyHint: "J" },
  { id: "defense", label: "Defense", keyHint: "K" },
];

const SLOT_LABEL_REGEX: Record<ActionSlot, RegExp> = {
  idle: /(^|[_\s-])(idle|nh_idle|hover|float|breath)([_\s-(]|$)/i,
  walk: /(^|[_\s-])(walk|run|side_run|nh_move|glide|dash|stride)([_\s-(]|$)/i,
  jump: /(^|[_\s-])(jump|nh_hop|hop|boost|leap)([_\s-(]|$)/i,
  attack:
    /(^|[_\s-])(punch|kick|sword_slash|slash|attack|shoot|rifle_shoot|rifle|bow_shot|bow|magic_cast|magic|cast|nh_pulse|pulse|tackle)([_\s-(]|$)/i,
  defense: /(^|[_\s-])(block|defense|guard|shield|nh_guard|crouch)([_\s-(]|$)/i,
};

const SLOT_PROMPT_REGEX: Record<ActionSlot, RegExp> = {
  idle: /\b(breathing idle|hovering|floating idle)\b/i,
  walk: /\b(walking cycle|running cycle|forward travel|forward glide)\b/i,
  jump: /\b(jump sequence|airborne jump|upward jump)\b/i,
  attack: /\b(sword slash|punch attack|front kick|firing muzzle|magic spell|energy pulse)\b/i,
  defense: /\b(defensive guard|braced guard|defensive brace|crouch and duck)\b/i,
};

interface LoadedClip {
  jobId: string;
  fps: number;
  facing: "right" | "left" | "front";
  images: HTMLImageElement[];
}

interface Particle {
  x: number;
  y: number;
  vx: number;
  vy: number;
  life: number;
  color: string;
  size: number;
}

interface DamagePop {
  x: number;
  y: number;
  vy: number;
  life: number;
  text: string;
  color: string;
}

const WORLD_W = 800;
const WORLD_H = 420;
const GROUND_Y = 356;

const PLATFORMS = [
  { x: 140, y: 268, w: 144, h: 16 },
  { x: 430, y: 214, w: 160, h: 16 },
];

const DUMMY = { x: 650, y: GROUND_Y, w: 36, h: 64 };

function pickBestJobForSlot(
  items: GenerateResult[],
  slot: ActionSlot
): string {
  const labelRx = SLOT_LABEL_REGEX[slot];
  // 1. Prefer exact label match (and prefer non-mirrored / right-facing base animation first)
  const labelMatches = items.filter((item) => labelRx.test(item.label));
  if (labelMatches.length > 0) {
    const preferred =
      labelMatches.find((m) => m.facing === "right" && m.source !== "mirror") ??
      labelMatches.find((m) => m.facing === "right") ??
      labelMatches[0];
    return preferred.job_id;
  }

  // 2. Fallback to strict multi-word prompt regex (avoids matching "stand"/"crouch" inside "victory")
  const promptRx = SLOT_PROMPT_REGEX[slot];
  const promptMatch = items.find((item) => promptRx.test(item.prompt));
  if (promptMatch) {
    return promptMatch.job_id;
  }

  // 3. Final fallback: prefer idle animation instead of random newest item (like victory)
  if (slot !== "idle") {
    const idleFallback = items.find((item) => SLOT_LABEL_REGEX.idle.test(item.label));
    if (idleFallback) return idleFallback.job_id;
  }
  return items[0]?.job_id ?? "";
}

export function PixelSandbox() {
  const { state } = useStudio();
  const canvasRef = useRef<HTMLCanvasElement | null>(null);

  const [selectedCharId, setSelectedCharId] = useState<string>(
    () =>
      state.selectedCharacter?.character_id ??
      state.result?.character_id ??
      state.characters[0]?.character_id ??
      "all"
  );
  const [spriteScale, setSpriteScale] = useState<number>(1.15);
  const [isFullscreen, setIsFullscreen] = useState<boolean>(false);
  const [hudState, setHudState] = useState<{
    action: ActionSlot;
    frame: number;
    total: number;
    grounded: boolean;
    hits: number;
  }>({ action: "idle", frame: 1, total: 8, grounded: true, hits: 0 });

  const pool = useMemo(() => {
    if (selectedCharId === "all") return state.history;
    const matched = state.history.filter((h) => h.character_id === selectedCharId);
    return matched.length > 0 ? matched : state.history;
  }, [state.history, selectedCharId]);

  const defaultSlots = useMemo<Record<ActionSlot, string>>(
    () => ({
      idle: pickBestJobForSlot(pool, "idle"),
      walk: pickBestJobForSlot(pool, "walk"),
      jump: pickBestJobForSlot(pool, "jump"),
      attack: pickBestJobForSlot(pool, "attack"),
      defense: pickBestJobForSlot(pool, "defense"),
    }),
    [pool]
  );

  const [slotOverrides, setSlotOverrides] = useState<Partial<Record<ActionSlot, string>>>({});
  const [slotFlipped, setSlotFlipped] = useState<Partial<Record<ActionSlot, boolean>>>({});

  const activeSlots: Record<ActionSlot, string> = useMemo(
    () => ({
      idle: slotOverrides.idle ?? defaultSlots.idle,
      walk: slotOverrides.walk ?? defaultSlots.walk,
      jump: slotOverrides.jump ?? defaultSlots.jump,
      attack: slotOverrides.attack ?? defaultSlots.attack,
      defense: slotOverrides.defense ?? defaultSlots.defense,
    }),
    [slotOverrides, defaultSlots]
  );

  const clipsRef = useRef<Partial<Record<ActionSlot, LoadedClip>>>({});
  const keysRef = useRef<Record<string, boolean>>({});
  const virtualActionRef = useRef<ActionSlot | null>(null);
  const scaleRef = useRef<number>(spriteScale);
  const flippedRef = useRef<Partial<Record<ActionSlot, boolean>>>(slotFlipped);
  useEffect(() => {
    scaleRef.current = spriteScale;
  }, [spriteScale]);
  useEffect(() => {
    flippedRef.current = slotFlipped;
  }, [slotFlipped]);

  // Preload HTMLImageElement arrays for every assigned slot
  useEffect(() => {
    let cancelled = false;
    const byId = new Map(state.history.map((h) => [h.job_id, h]));

    (Object.keys(activeSlots) as ActionSlot[]).forEach((slot) => {
      const jobId = activeSlots[slot];
      const job = byId.get(jobId);
      if (!job) {
        delete clipsRef.current[slot];
        return;
      }
      const imgs: HTMLImageElement[] = [];
      let loadedCount = 0;
      job.frame_urls.forEach((u, idx) => {
        const img = new Image();
        img.crossOrigin = "anonymous";
        img.onload = () => {
          loadedCount += 1;
          if (!cancelled && loadedCount === job.frame_urls.length) {
            clipsRef.current[slot] = {
              jobId: job.job_id,
              fps: job.fps,
              facing: job.facing,
              images: imgs,
            };
          }
        };
        img.src = assetUrl(u);
        imgs[idx] = img;
      });
    });

    return () => {
      cancelled = true;
    };
  }, [activeSlots, state.history]);

  // Keyboard bindings
  useEffect(() => {
    const onDown = (e: KeyboardEvent) => {
      const tag = (e.target as HTMLElement | null)?.tagName;
      if (tag === "INPUT" || tag === "TEXTAREA" || tag === "SELECT") return;
      const k = e.key.toLowerCase();
      if (k === "escape") {
        setIsFullscreen(false);
        return;
      }
      if (k === "f" && !e.metaKey && !e.ctrlKey) {
        e.preventDefault();
        setIsFullscreen((prev) => !prev);
        return;
      }
      if ([" ", "arrowup", "arrowdown", "arrowleft", "arrowright"].includes(k)) {
        e.preventDefault();
      }
      keysRef.current[k] = true;
    };
    const onUp = (e: KeyboardEvent) => {
      keysRef.current[e.key.toLowerCase()] = false;
    };
    window.addEventListener("keydown", onDown);
    window.addEventListener("keyup", onUp);
    return () => {
      window.removeEventListener("keydown", onDown);
      window.removeEventListener("keyup", onUp);
    };
  }, []);

  // 60 FPS Pixel Arena Game Loop
  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    const ctx = canvas.getContext("2d");
    if (!ctx) return;

    let rafId = 0;
    let lastTime = performance.now();

    const player = {
      x: 220,
      y: GROUND_Y,
      vx: 0,
      vy: 0,
      facing: 1 as 1 | -1,
      grounded: true,
      action: "idle" as ActionSlot,
      animTime: 0,
      attackLock: 0,
      attackHasHit: false,
    };

    const dummy = {
      flash: 0,
      wobble: 0,
      hits: 0,
    };

    const clouds = [
      { x: 90, y: 58, w: 68 },
      { x: 340, y: 42, w: 88 },
      { x: 610, y: 74, w: 64 },
    ];
    const particles: Particle[] = [];
    const pops: DamagePop[] = [];
    let hudTick = 0;

    const triggerAttack = () => {
      const clip = clipsRef.current.attack ?? clipsRef.current.idle;
      const dur = clip ? clip.images.length / Math.max(4, clip.fps) : 0.55;
      player.action = "attack";
      player.animTime = 0;
      player.attackLock = Math.max(0.35, Math.min(1.1, dur));
      player.attackHasHit = false;
    };

    const spawnHitFx = (x: number, y: number, crit: boolean) => {
      const colors = crit
        ? ["#facc15", "#fb923c", "#ffffff"]
        : ["#38bdf8", "#34d399", "#ffffff"];
      for (let i = 0; i < 12; i++) {
        const angle = (Math.PI * 2 * i) / 12 + Math.random() * 0.4;
        const spd = 70 + Math.random() * 140;
        particles.push({
          x,
          y,
          vx: Math.cos(angle) * spd,
          vy: Math.sin(angle) * spd - 40,
          life: 0.35 + Math.random() * 0.2,
          color: colors[i % colors.length],
          size: Math.random() > 0.5 ? 4 : 3,
        });
      }
      pops.push({
        x: x + (Math.random() * 18 - 9),
        y: y - 24,
        vy: -55,
        life: 0.75,
        text: crit ? "CRIT -28" : "-15",
        color: crit ? "#f59e0b" : "#ef4444",
      });
    };

    const drawPixelWorld = (dt: number) => {
      // Sky bands (crisp pixel sky)
      const skyBands = ["#cfe9ff", "#dff1ff", "#eef7ff", "#f8fbff"];
      const bandH = Math.ceil(GROUND_Y / skyBands.length);
      skyBands.forEach((col, i) => {
        ctx.fillStyle = col;
        ctx.fillRect(0, i * bandH, WORLD_W, bandH);
      });

      // Pixel Sun
      ctx.fillStyle = "#fde68a";
      ctx.fillRect(686, 36, 44, 44);
      ctx.fillStyle = "#fef08a";
      ctx.fillRect(692, 42, 32, 32);

      // Drifting pixel clouds
      ctx.fillStyle = "#ffffff";
      clouds.forEach((c) => {
        c.x += dt * 10;
        if (c.x > WORLD_W + 40) c.x = -c.w - 20;
        const cx = Math.round(c.x);
        ctx.fillRect(cx, c.y, c.w, 16);
        ctx.fillRect(cx + 10, c.y - 8, c.w - 20, 8);
        ctx.fillStyle = "#e2e8f0";
        ctx.fillRect(cx + 4, c.y + 12, c.w - 8, 4);
        ctx.fillStyle = "#ffffff";
      });

      // Parallax distant pixel hills
      const parallax = (player.x - WORLD_W / 2) * 0.06;
      ctx.fillStyle = "#b8d8be";
      for (let i = -1; i < 6; i++) {
        const hx = Math.round(i * 180 - parallax);
        ctx.fillRect(hx + 24, GROUND_Y - 76, 132, 76);
        ctx.fillRect(hx + 44, GROUND_Y - 96, 92, 20);
        ctx.fillRect(hx + 64, GROUND_Y - 108, 52, 12);
      }
      ctx.fillStyle = "#95c49f";
      for (let i = -1; i < 7; i++) {
        const hx = Math.round(i * 150 - parallax * 1.6);
        ctx.fillRect(hx + 10, GROUND_Y - 44, 110, 44);
        ctx.fillRect(hx + 28, GROUND_Y - 56, 74, 12);
      }

      // Floating pixel platforms
      PLATFORMS.forEach((p) => {
        ctx.fillStyle = "#18181b";
        ctx.fillRect(p.x - 2, p.y - 2, p.w + 4, p.h + 4);
        ctx.fillStyle = "#4ade80";
        ctx.fillRect(p.x, p.y, p.w, 5);
        ctx.fillStyle = "#92400e";
        ctx.fillRect(p.x, p.y + 5, p.w, p.h - 5);
        ctx.fillStyle = "#b45309";
        for (let bx = p.x + 4; bx < p.x + p.w - 8; bx += 16) {
          ctx.fillRect(bx, p.y + 7, 10, 5);
        }
      });

      // Ground tiles (grass top + pixel dirt blocks)
      ctx.fillStyle = "#18181b";
      ctx.fillRect(0, GROUND_Y, WORLD_W, 2);
      ctx.fillStyle = "#22c55e";
      ctx.fillRect(0, GROUND_Y + 2, WORLD_W, 10);
      ctx.fillStyle = "#16a34a";
      for (let gx = 0; gx < WORLD_W; gx += 16) {
        ctx.fillRect(gx, GROUND_Y + 8, 8, 4);
      }
      ctx.fillStyle = "#854d0e";
      ctx.fillRect(0, GROUND_Y + 12, WORLD_W, WORLD_H - GROUND_Y - 12);
      ctx.fillStyle = "#a16207";
      for (let ty = GROUND_Y + 18; ty < WORLD_H; ty += 20) {
        const offset = ((ty - GROUND_Y) / 20) % 2 === 0 ? 0 : 16;
        for (let tx = offset; tx < WORLD_W; tx += 32) {
          ctx.fillRect(tx, ty, 24, 12);
        }
      }

      // Interactive Pixel Training Dummy
      const wobbleX = dummy.wobble > 0 ? Math.round(Math.sin(dummy.wobble * 48) * 5) : 0;
      const dx = DUMMY.x + wobbleX;
      const dy = DUMMY.y;
      // Wooden post
      ctx.fillStyle = "#18181b";
      ctx.fillRect(dx - 5, dy - 62, 10, 62);
      ctx.fillStyle = "#78350f";
      ctx.fillRect(dx - 3, dy - 60, 6, 60);
      // Crossbar arms
      ctx.fillStyle = "#18181b";
      ctx.fillRect(dx - 20, dy - 44, 40, 8);
      ctx.fillStyle = "#92400e";
      ctx.fillRect(dx - 18, dy - 42, 36, 4);
      // Straw torso + target
      ctx.fillStyle = "#18181b";
      ctx.fillRect(dx - 14, dy - 56, 28, 34);
      ctx.fillStyle = dummy.flash > 0 ? "#ffffff" : "#f59e0b";
      ctx.fillRect(dx - 12, dy - 54, 24, 30);
      if (dummy.flash <= 0) {
        ctx.fillStyle = "#ef4444";
        ctx.fillRect(dx - 6, dy - 46, 12, 12);
        ctx.fillStyle = "#ffffff";
        ctx.fillRect(dx - 2, dy - 42, 4, 4);
      }
      // Dummy head
      ctx.fillStyle = "#18181b";
      ctx.fillRect(dx - 10, dy - 72, 20, 16);
      ctx.fillStyle = dummy.flash > 0 ? "#ffffff" : "#fde68a";
      ctx.fillRect(dx - 8, dy - 70, 16, 12);
    };

    const tick = (now: number) => {
      const dt = Math.min(0.05, (now - lastTime) / 1000);
      lastTime = now;

      const keys = keysRef.current;
      const vAct = virtualActionRef.current;
      const moveLeft = Boolean(keys["a"] || keys["arrowleft"]);
      const moveRight = Boolean(keys["d"] || keys["arrowright"]);
      const wantJump = Boolean(keys["w"] || keys[" "] || keys["arrowup"] || vAct === "jump");
      const wantAttack = Boolean(keys["j"] || keys["z"] || vAct === "attack");
      const wantDefend = Boolean(keys["k"] || keys["x"] || vAct === "defense");

      if (vAct === "jump" || vAct === "attack") {
        virtualActionRef.current = null;
      }

      if (dummy.flash > 0) dummy.flash = Math.max(0, dummy.flash - dt);
      if (dummy.wobble > 0) dummy.wobble = Math.max(0, dummy.wobble - dt);

      // State & movement physics
      if (player.attackLock > 0) {
        player.attackLock = Math.max(0, player.attackLock - dt);
        player.vx *= 0.82;
        // Check hit on dummy mid-attack
        if (!player.attackHasHit && player.attackLock < 0.45) {
          const dist = Math.abs(player.x - DUMMY.x);
          const facingDummy = (DUMMY.x - player.x) * player.facing >= -20;
          if (dist < 115 && facingDummy) {
            player.attackHasHit = true;
            dummy.flash = 0.14;
            dummy.wobble = 0.35;
            dummy.hits += 1;
            spawnHitFx(DUMMY.x, DUMMY.y - 42, dummy.hits % 3 === 0);
          }
        }
      } else if (wantAttack) {
        triggerAttack();
      } else if (wantDefend && player.grounded) {
        player.vx *= 0.72;
        if (moveLeft && !moveRight) player.facing = -1;
        else if (moveRight && !moveLeft) player.facing = 1;
        if (player.action !== "defense") {
          player.action = "defense";
          player.animTime = 0;
        }
      } else {
        const speed = 235;
        if (moveLeft && !moveRight) {
          player.vx = -speed;
          player.facing = -1;
        } else if (moveRight && !moveLeft) {
          player.vx = speed;
          player.facing = 1;
        } else {
          player.vx *= 0.72;
          if (Math.abs(player.vx) < 4) player.vx = 0;
        }

        if (wantJump && player.grounded) {
          player.vy = -510;
          player.grounded = false;
          player.action = "jump";
          player.animTime = 0;
        }

        const nextAction: ActionSlot = !player.grounded
          ? "jump"
          : Math.abs(player.vx) > 15
            ? "walk"
            : "idle";
        if (player.action !== nextAction) {
          player.action = nextAction;
          player.animTime = 0;
        }
      }

      // Integrate velocity + platform collisions
      const prevY = player.y;
      player.x = Math.max(38, Math.min(WORLD_W - 38, player.x + player.vx * dt));
      player.vy += 1280 * dt;
      player.y += player.vy * dt;
      player.grounded = false;

      if (player.vy >= 0) {
        for (const p of PLATFORMS) {
          if (
            player.x >= p.x - 10 &&
            player.x <= p.x + p.w + 10 &&
            prevY <= p.y + 4 &&
            player.y >= p.y
          ) {
            player.y = p.y;
            player.vy = 0;
            player.grounded = true;
            break;
          }
        }
      }

      if (player.y >= GROUND_Y) {
        player.y = GROUND_Y;
        player.vy = 0;
        player.grounded = true;
      }

      player.animTime += dt;

      // Render world
      ctx.imageSmoothingEnabled = false;
      drawPixelWorld(dt);

      // Draw current sprite frame
      const clip =
        clipsRef.current[player.action] ??
        clipsRef.current.idle ??
        Object.values(clipsRef.current)[0];

      let curIdx = 0;
      let totalFrames = 1;
      if (clip && clip.images.length > 0) {
        totalFrames = clip.images.length;
        const rawIdx = Math.floor(player.animTime * clip.fps);
        curIdx =
          player.action === "attack"
            ? Math.min(totalFrames - 1, rawIdx)
            : rawIdx % totalFrames;
        const frameImg = clip.images[curIdx];
        if (frameImg && frameImg.complete && frameImg.naturalWidth > 0) {
          const targetH = Math.round(108 * scaleRef.current);
          const drawH = targetH;
          const drawW = Math.round((frameImg.naturalWidth / frameImg.naturalHeight) * drawH);

          // Flip automatically if desired facing opposes the sheet's native facing (plus optional per-slot manual invert)
          const nativeDir = clip.facing === "left" ? -1 : 1;
          const manualInvert = Boolean(flippedRef.current[player.action]);
          const needFlip = (player.facing !== nativeDir) !== manualInvert;

          // Offset by ~8% bottom padding from sheet_slicer so feet sit flush on the ground line
          const bottomPadOffset = Math.round(drawH * 0.085);
          ctx.save();
          ctx.translate(Math.round(player.x), Math.round(player.y));
          if (needFlip) ctx.scale(-1, 1);
          ctx.drawImage(
            frameImg,
            Math.round(-drawW / 2),
            Math.round(-drawH + bottomPadOffset),
            drawW,
            drawH
          );
          ctx.restore();
        }
      } else {
        // Fallback pixel placeholder if no sprite sheets generated yet
        ctx.fillStyle = "#2563eb";
        ctx.fillRect(Math.round(player.x - 16), Math.round(player.y - 48), 32, 48);
      }

      // Update & draw hit particles
      for (let i = particles.length - 1; i >= 0; i--) {
        const pt = particles[i];
        pt.life -= dt;
        if (pt.life <= 0) {
          particles.splice(i, 1);
          continue;
        }
        pt.x += pt.vx * dt;
        pt.y += pt.vy * dt;
        pt.vy += 320 * dt;
        ctx.fillStyle = pt.color;
        ctx.fillRect(Math.round(pt.x), Math.round(pt.y), pt.size, pt.size);
      }

      // Floating pixel damage text
      ctx.font = "bold 13px monospace";
      ctx.textAlign = "center";
      for (let i = pops.length - 1; i >= 0; i--) {
        const pop = pops[i];
        pop.life -= dt;
        if (pop.life <= 0) {
          pops.splice(i, 1);
          continue;
        }
        pop.y += pop.vy * dt;
        ctx.fillStyle = "#18181b";
        ctx.fillText(pop.text, Math.round(pop.x) + 1, Math.round(pop.y) + 1);
        ctx.fillStyle = pop.color;
        ctx.fillText(pop.text, Math.round(pop.x), Math.round(pop.y));
      }

      hudTick += dt;
      if (hudTick > 0.08) {
        hudTick = 0;
        setHudState({
          action: player.action,
          frame: curIdx + 1,
          total: totalFrames,
          grounded: player.grounded,
          hits: dummy.hits,
        });
      }

      rafId = window.requestAnimationFrame(tick);
    };

    rafId = window.requestAnimationFrame(tick);
    return () => window.cancelAnimationFrame(rafId);
  }, []);

  if (state.history.length === 0) {
    return (
      <section className="pixel-card flex min-h-[460px] flex-col items-center justify-center rounded-lg p-8 text-center">
        <h2 className="font-pixel text-[15px] font-bold text-[var(--ink-primary)]">
          NO SPRITES TO PLAY YET
        </h2>
        <p className="mt-2 max-w-md text-[13px] text-[var(--ink-secondary)]">
          Generate at least one sprite sheet in Studio mode first, then switch back to Sandbox to walk, jump, attack, and guard in the pixel arena.
        </p>
      </section>
    );
  }

  return (
    <div className="grid grid-cols-1 items-start gap-5 lg:grid-cols-[minmax(0,1fr)_320px]">
      <section
        className={
          isFullscreen
            ? "fixed inset-0 z-50 flex flex-col bg-[#18181b]"
            : "pixel-card overflow-hidden rounded-lg"
        }
      >
        <div className="flex flex-wrap items-center justify-between gap-2 border-b-[1.5px] border-[var(--border-ink)] bg-[var(--bg-surface)] px-4 py-2.5">
          <div className="flex items-center gap-2">
            <span className="font-pixel rounded-[3px] bg-[var(--accent-primary)] px-1.5 py-0.5 text-[9px] text-white">
              LIVE ARENA
            </span>
            <span className="font-mono text-[12px] font-semibold text-[var(--ink-primary)]">
              STATE: {hudState.action.toUpperCase()}
            </span>
            <span className="font-mono text-[11.5px] text-[var(--ink-secondary)]">
              · F{hudState.frame}/{hudState.total}
            </span>
          </div>

          <div className="flex items-center gap-3 font-mono text-[11.5px] text-[var(--ink-secondary)]">
            <span>Dummy hits: {hudState.hits}</span>
            <label className="flex items-center gap-1.5">
              <span>Size</span>
              <input
                type="range"
                min={0.75}
                max={1.8}
                step={0.05}
                value={spriteScale}
                onChange={(e) => setSpriteScale(Number(e.target.value))}
                className="w-20 accent-[var(--accent-primary)]"
              />
            </label>
            <button
              type="button"
              onClick={() => setIsFullscreen((prev) => !prev)}
              className={
                isFullscreen
                  ? "pixel-btn-primary rounded bg-[var(--ink-primary)] px-2.5 py-1 font-sans text-[11.5px] font-semibold text-white"
                  : "pixel-btn-secondary rounded px-2.5 py-1 font-sans text-[11.5px] font-semibold"
              }
            >
              {isFullscreen ? "Exit Fullscreen (Esc)" : "Fullscreen (F)"}
            </button>
          </div>
        </div>

        <div
          className={
            isFullscreen
              ? "flex min-h-0 flex-1 items-center justify-center overflow-hidden bg-[#18181b]"
              : "bg-[#cfe9ff]"
          }
        >
          <canvas
            ref={canvasRef}
            width={WORLD_W}
            height={WORLD_H}
            className={
              isFullscreen
                ? "pixelated h-full w-full object-contain"
                : "pixelated block h-auto w-full"
            }
          />
        </div>

        <div className="flex flex-wrap items-center justify-between gap-2 border-t-[1.5px] border-[var(--border-ink)] bg-[var(--bg-canvas)] px-4 py-2.5">
          <div className="flex flex-wrap items-center gap-2 text-[11.5px] text-[var(--ink-secondary)]">
            <span className="rounded border border-[var(--border-ink)] bg-white px-2 py-0.5 font-mono text-[11px] font-semibold text-[var(--ink-primary)] shadow-[1px_1px_0px_#18181b]">
              A / D
            </span>
            <span>Walk</span>
            <span className="rounded border border-[var(--border-ink)] bg-white px-2 py-0.5 font-mono text-[11px] font-semibold text-[var(--ink-primary)] shadow-[1px_1px_0px_#18181b]">
              Space
            </span>
            <span>Jump</span>
            <span className="rounded border border-[var(--border-ink)] bg-white px-2 py-0.5 font-mono text-[11px] font-semibold text-[var(--ink-primary)] shadow-[1px_1px_0px_#18181b]">
              J
            </span>
            <span>Attack</span>
            <span className="rounded border border-[var(--border-ink)] bg-white px-2 py-0.5 font-mono text-[11px] font-semibold text-[var(--ink-primary)] shadow-[1px_1px_0px_#18181b]">
              K
            </span>
            <span>Defense</span>
          </div>

          <div className="flex items-center gap-1.5">
            <button
              type="button"
              onClick={() => {
                virtualActionRef.current = "jump";
              }}
              className="pixel-btn-secondary rounded px-2.5 py-1 text-[11.5px] font-semibold"
            >
              Jump
            </button>
            <button
              type="button"
              onClick={() => {
                virtualActionRef.current = "attack";
              }}
              className="pixel-btn-primary rounded bg-[var(--accent-primary)] px-2.5 py-1 text-[11.5px] font-semibold text-white"
            >
              Attack
            </button>
            <button
              type="button"
              onMouseDown={() => {
                virtualActionRef.current = "defense";
              }}
              onMouseUp={() => {
                virtualActionRef.current = null;
              }}
              onMouseLeave={() => {
                virtualActionRef.current = null;
              }}
              className="pixel-btn-secondary rounded px-2.5 py-1 text-[11.5px] font-semibold"
            >
              Guard
            </button>
          </div>
        </div>
      </section>

      <aside className="pixel-card flex flex-col gap-3.5 rounded-lg p-4">
        <div className="flex items-center gap-2">
          <span className="font-pixel rounded-[3px] bg-[var(--ink-primary)] px-1.5 py-0.5 text-[9px] text-white">
            RIG
          </span>
          <h2 className="text-[14px] font-semibold text-[var(--ink-primary)]">
            Animation bindings
          </h2>
        </div>

        {state.characters.length > 0 ? (
          <div>
            <label
              htmlFor="sandbox-char"
              className="mb-1 block text-[12px] font-medium text-[var(--ink-secondary)]"
            >
              Character filter
            </label>
            <select
              id="sandbox-char"
              value={selectedCharId}
              onChange={(e) => {
                setSelectedCharId(e.target.value);
                setSlotOverrides({});
              }}
              className="w-full rounded-md border border-[var(--border-hairline)] bg-[var(--bg-canvas)] px-2.5 py-1.5 text-[12.5px] text-[var(--ink-primary)] outline-none focus:border-[var(--accent-primary)]"
            >
              <option value="all">All generated sprites ({state.history.length})</option>
              {state.characters.map((c) => (
                <option key={c.character_id} value={c.character_id}>
                  {c.name} ({c.animation_count} anims)
                </option>
              ))}
            </select>
          </div>
        ) : null}

        <div className="flex flex-col gap-2.5">
          {SLOTS.map((slot) => (
            <div key={slot.id}>
              <div className="mb-1 flex items-center justify-between">
                <label
                  htmlFor={`slot-${slot.id}`}
                  className="text-[12px] font-semibold text-[var(--ink-primary)]"
                >
                  {slot.label}
                </label>
                <span className="font-mono text-[10.5px] text-[var(--ink-secondary)]">
                  {slot.keyHint}
                </span>
              </div>
              <div className="flex items-center gap-1.5">
                <select
                  id={`slot-${slot.id}`}
                  value={activeSlots[slot.id]}
                  onChange={(e) =>
                    setSlotOverrides((prev) => ({ ...prev, [slot.id]: e.target.value }))
                  }
                  className="min-w-0 flex-1 rounded-md border border-[var(--border-hairline)] bg-[var(--bg-canvas)] px-2.5 py-1.5 text-[12px] text-[var(--ink-primary)] outline-none focus:border-[var(--accent-primary)]"
                >
                  {pool.map((item) => (
                    <option key={item.job_id} value={item.job_id}>
                      {item.character_name ? `${item.character_name} · ` : ""}
                      {item.label} ({item.frame_count}F · {item.facing})
                    </option>
                  ))}
                </select>
                <button
                  type="button"
                  title="Invert horizontal facing for this slot"
                  onClick={() =>
                    setSlotFlipped((prev) => ({ ...prev, [slot.id]: !prev[slot.id] }))
                  }
                  className={`shrink-0 rounded-md border px-2 py-1.5 font-mono text-[11px] font-semibold transition-colors ${
                    slotFlipped[slot.id]
                      ? "border-[var(--border-ink)] bg-[var(--ink-primary)] text-white"
                      : "border-[var(--border-hairline)] bg-[var(--bg-canvas)] text-[var(--ink-secondary)] hover:border-[var(--border-ink)] hover:text-[var(--ink-primary)]"
                  }`}
                >
                  ⇄
                </button>
              </div>
            </div>
          ))}
        </div>

        <p className="rounded-md border border-[var(--border-hairline)] bg-[var(--bg-canvas)] p-2.5 text-[11.5px] leading-relaxed text-[var(--ink-secondary)]">
          Walk up to the training dummy on the right and press <strong className="text-[var(--ink-primary)]">J</strong> to test hit frames, or jump onto the pixel platforms with <strong className="text-[var(--ink-primary)]">Space</strong>.
        </p>
      </aside>
    </div>
  );
}
