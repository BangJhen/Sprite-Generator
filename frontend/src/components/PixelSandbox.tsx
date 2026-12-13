"use client";

import { useEffect, useMemo, useRef, useState } from "react";
import { useStudio } from "@/components/StudioProvider";
import { assetUrl, type GenerateResult } from "@/lib/api";

type PlayerSlot =
  | "idle"
  | "walk"
  | "jump"
  | "dash"
  | "attack"
  | "kick"
  | "defense"
  | "hurt"
  | "victory"
  | "defeat";

type EnemySlot = "idle" | "walk" | "attack" | "hurt" | "victory" | "defeat";

const PLAYER_SLOTS: { id: PlayerSlot; label: string; keyHint: string }[] = [
  { id: "idle", label: "Idle", keyHint: "Stand" },
  { id: "walk", label: "Walk / Run", keyHint: "A / D" },
  { id: "jump", label: "Jump", keyHint: "Space" },
  { id: "dash", label: "Dash", keyHint: "Shift / L" },
  { id: "attack", label: "Attack / Punch", keyHint: "J" },
  { id: "kick", label: "Kick", keyHint: "U" },
  { id: "defense", label: "Defense", keyHint: "K" },
  { id: "hurt", label: "Hurt", keyHint: "On Hit" },
  { id: "victory", label: "Victory", keyHint: "Win" },
  { id: "defeat", label: "Defeat", keyHint: "KO" },
];

const ENEMY_SLOTS: { id: EnemySlot; label: string }[] = [
  { id: "idle", label: "Enemy Idle" },
  { id: "walk", label: "Enemy Walk" },
  { id: "attack", label: "Enemy Attack" },
  { id: "hurt", label: "Enemy Hurt" },
  { id: "victory", label: "Enemy Victory" },
  { id: "defeat", label: "Enemy Defeat" },
];

const SLOT_LABEL_REGEX: Record<PlayerSlot, RegExp> = {
  idle: /(^|[_\s-])(idle|nh_idle|hover|float|breath)([_\s-(]|$)/i,
  walk: /(^|[_\s-])(walk|run|side_run|nh_move|glide|stride)([_\s-(]|$)/i,
  jump: /(^|[_\s-])(jump|nh_hop|hop|boost|leap)([_\s-(]|$)/i,
  dash: /(^|[_\s-])(dash|nh_dash|zip_dash|evade|dodge)([_\s-(]|$)/i,
  attack:
    /(^|[_\s-])(punch|sword_slash|slash|attack|shoot|rifle_shoot|rifle|bow_shot|bow|magic_cast|magic|cast|nh_pulse|pulse|tackle)([_\s-(]|$)/i,
  kick: /(^|[_\s-])(kick|high_kick)([_\s-(]|$)/i,
  defense: /(^|[_\s-])(block|defense|guard|shield|nh_guard|crouch)([_\s-(]|$)/i,
  hurt: /(^|[_\s-])(hurt|nh_hurt|hit|damage|stagger)([_\s-(]|$)/i,
  victory: /(^|[_\s-])(victory|win|cheer|nh_celebrate|celebrate)([_\s-(]|$)/i,
  defeat: /(^|[_\s-])(defeat|ko|die|death|fall|collapse)([_\s-(]|$)/i,
};

const SLOT_PROMPT_REGEX: Record<PlayerSlot, RegExp> = {
  idle: /\b(breathing idle|hovering|floating idle)\b/i,
  walk: /\b(walking cycle|running cycle|forward travel|forward glide)\b/i,
  jump: /\b(jump sequence|airborne jump|upward jump)\b/i,
  dash: /\b(forward dash|evade burst|zip dash)\b/i,
  attack: /\b(sword slash|punch attack|firing muzzle|magic spell|energy pulse)\b/i,
  kick: /\b(front kick|kick strike)\b/i,
  defense: /\b(defensive guard|braced guard|defensive brace|crouch and duck)\b/i,
  hurt: /\b(hit reaction|knockback stagger|dizzy or shocked)\b/i,
  victory: /\b(victory celebration|joyful celebration|fist pump)\b/i,
  defeat: /\b(knock-out collapse|lying defeated)\b/i,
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
const PLAYER_MAX_HP = 100;
const ENEMY_MAX_HP = 150;

const PLATFORMS = [
  { x: 140, y: 268, w: 144, h: 16 },
  { x: 430, y: 214, w: 160, h: 16 },
];

function pickBestJobForSlot(
  items: GenerateResult[],
  slot: PlayerSlot
): string {
  const labelRx = SLOT_LABEL_REGEX[slot];
  const labelMatches = items.filter((item) => labelRx.test(item.label));
  if (labelMatches.length > 0) {
    const preferred =
      labelMatches.find((m) => m.facing === "right" && m.source !== "mirror") ??
      labelMatches.find((m) => m.facing === "right") ??
      labelMatches[0];
    return preferred.job_id;
  }

  const promptRx = SLOT_PROMPT_REGEX[slot];
  const promptMatch = items.find((item) => promptRx.test(item.prompt));
  if (promptMatch) return promptMatch.job_id;

  // Fallback to walk or idle if an optional combat state wasn't generated yet
  if (slot === "defeat" || slot === "hurt") {
    const idleItem = items.find((item) => SLOT_LABEL_REGEX.idle.test(item.label));
    if (idleItem) return idleItem.job_id;
  }
  if (slot !== "idle") {
    const idleItem = items.find((item) => SLOT_LABEL_REGEX.idle.test(item.label));
    if (idleItem) return idleItem.job_id;
  }
  return items[0]?.job_id ?? "";
}

function preloadClipMap<T extends string>(
  slots: Record<T, string>,
  byId: Map<string, GenerateResult>,
  targetRef: React.MutableRefObject<Partial<Record<T, LoadedClip>>>
): () => void {
  let cancelled = false;
  (Object.keys(slots) as T[]).forEach((slot) => {
    const jobId = slots[slot];
    const job = byId.get(jobId);
    if (!job) {
      delete targetRef.current[slot];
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
          targetRef.current[slot] = {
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
}

export function PixelSandbox() {
  const { state } = useStudio();
  const canvasRef = useRef<HTMLCanvasElement | null>(null);

  const [selectedCharId, setSelectedCharId] = useState<string>(() => {
    const preferred =
      state.selectedCharacter?.character_id ??
      state.result?.character_id ??
      state.characters.find((c) => c.animation_count > 0 && !/golem|boss|enemy/i.test(c.name))
        ?.character_id ??
      state.characters[0]?.character_id ??
      "all";
    return preferred;
  });

  const [enemyCharId, setEnemyCharId] = useState<string>(() => {
    const golem = state.characters.find(
      (c) =>
        c.animation_count > 0 &&
        c.character_id !== (state.selectedCharacter?.character_id ?? "") &&
        /golem|boss|enemy|slime|monster|orc/i.test(c.name)
    );
    if (golem) return golem.character_id;
    const other = state.characters.find(
      (c) =>
        c.animation_count > 0 &&
        c.character_id !==
          (state.selectedCharacter?.character_id ?? state.characters[0]?.character_id ?? "")
    );
    return other?.character_id ?? "dummy";
  });

  const [rigTab, setRigTab] = useState<"player" | "enemy">("player");
  const [enemyCount, setEnemyCount] = useState<1 | 2 | 3>(2);
  const [spriteScale, setSpriteScale] = useState<number>(1.15);
  const [isFullscreen, setIsFullscreen] = useState<boolean>(false);
  const [isStarted, setIsStarted] = useState<boolean>(false);

  const [hudState, setHudState] = useState<{
    action: PlayerSlot;
    frame: number;
    total: number;
    playerHp: number;
    enemyHpTotal: number;
    enemyHpMax: number;
    enemiesAlive: number;
    enemiesTotal: number;
    wave: number;
    kills: number;
    outcome: "fighting" | "victory" | "defeat";
    hits: number;
  }>({
    action: "idle",
    frame: 1,
    total: 8,
    playerHp: PLAYER_MAX_HP,
    enemyHpTotal: ENEMY_MAX_HP * 2,
    enemyHpMax: ENEMY_MAX_HP * 2,
    enemiesAlive: 2,
    enemiesTotal: 2,
    wave: 1,
    kills: 0,
    outcome: "fighting",
    hits: 0,
  });

  const pool = useMemo(() => {
    if (selectedCharId === "all") return state.history;
    const matched = state.history.filter((h) => h.character_id === selectedCharId);
    return matched.length > 0 ? matched : state.history;
  }, [state.history, selectedCharId]);

  const enemyPool = useMemo(() => {
    if (enemyCharId === "dummy") return [];
    const matched = state.history.filter((h) => h.character_id === enemyCharId);
    return matched.length > 0 ? matched : state.history;
  }, [state.history, enemyCharId]);

  const enemyCharObj = useMemo(
    () => state.characters.find((c) => c.character_id === enemyCharId) ?? null,
    [state.characters, enemyCharId]
  );

  const defaultSlots = useMemo<Record<PlayerSlot, string>>(
    () => ({
      idle: pickBestJobForSlot(pool, "idle"),
      walk: pickBestJobForSlot(pool, "walk"),
      jump: pickBestJobForSlot(pool, "jump"),
      dash: pickBestJobForSlot(pool, "dash"),
      attack: pickBestJobForSlot(pool, "attack"),
      kick: pickBestJobForSlot(pool, "kick"),
      defense: pickBestJobForSlot(pool, "defense"),
      hurt: pickBestJobForSlot(pool, "hurt"),
      victory: pickBestJobForSlot(pool, "victory"),
      defeat: pickBestJobForSlot(pool, "defeat"),
    }),
    [pool]
  );

  const defaultEnemySlots = useMemo<Record<EnemySlot, string>>(
    () => ({
      idle: pickBestJobForSlot(enemyPool, "idle"),
      walk: pickBestJobForSlot(enemyPool, "walk"),
      attack: pickBestJobForSlot(enemyPool, "attack"),
      hurt: pickBestJobForSlot(enemyPool, "hurt"),
      victory: pickBestJobForSlot(enemyPool, "victory"),
      defeat: pickBestJobForSlot(enemyPool, "defeat"),
    }),
    [enemyPool]
  );

  const [slotOverrides, setSlotOverrides] = useState<Partial<Record<PlayerSlot, string>>>({});
  const [slotFlipped, setSlotFlipped] = useState<Partial<Record<PlayerSlot, boolean>>>({});
  const [enemyOverrides, setEnemyOverrides] = useState<Partial<Record<EnemySlot, string>>>({});
  const [enemyFlipped, setEnemyFlipped] = useState<Partial<Record<EnemySlot, boolean>>>({});

  const activeSlots: Record<PlayerSlot, string> = useMemo(
    () => ({
      idle: slotOverrides.idle ?? defaultSlots.idle,
      walk: slotOverrides.walk ?? defaultSlots.walk,
      jump: slotOverrides.jump ?? defaultSlots.jump,
      dash: slotOverrides.dash ?? defaultSlots.dash,
      attack: slotOverrides.attack ?? defaultSlots.attack,
      kick: slotOverrides.kick ?? defaultSlots.kick,
      defense: slotOverrides.defense ?? defaultSlots.defense,
      hurt: slotOverrides.hurt ?? defaultSlots.hurt,
      victory: slotOverrides.victory ?? defaultSlots.victory,
      defeat: slotOverrides.defeat ?? defaultSlots.defeat,
    }),
    [slotOverrides, defaultSlots]
  );

  const activeEnemySlots: Record<EnemySlot, string> = useMemo(
    () => ({
      idle: enemyOverrides.idle ?? defaultEnemySlots.idle,
      walk: enemyOverrides.walk ?? defaultEnemySlots.walk,
      attack: enemyOverrides.attack ?? defaultEnemySlots.attack,
      hurt: enemyOverrides.hurt ?? defaultEnemySlots.hurt,
      victory: enemyOverrides.victory ?? defaultEnemySlots.victory,
      defeat: enemyOverrides.defeat ?? defaultEnemySlots.defeat,
    }),
    [enemyOverrides, defaultEnemySlots]
  );

  const clipsRef = useRef<Partial<Record<PlayerSlot, LoadedClip>>>({});
  const enemyClipsRef = useRef<Partial<Record<EnemySlot, LoadedClip>>>({});
  const keysRef = useRef<Record<string, boolean>>({});
  const virtualActionRef = useRef<PlayerSlot | null>(null);
  const resetQueueRef = useRef<boolean>(false);

  const scaleRef = useRef<number>(spriteScale);
  const flippedRef = useRef<Partial<Record<PlayerSlot, boolean>>>(slotFlipped);
  const enemyFlippedRef = useRef<Partial<Record<EnemySlot, boolean>>>(enemyFlipped);
  const hasEnemyActorRef = useRef<boolean>(enemyCharId !== "dummy");
  const enemyCountRef = useRef<1 | 2 | 3>(enemyCount);
  const nextWaveQueueRef = useRef<boolean>(false);
  const isStartedRef = useRef<boolean>(isStarted);

  useEffect(() => {
    scaleRef.current = spriteScale;
  }, [spriteScale]);

  useEffect(() => {
    flippedRef.current = slotFlipped;
  }, [slotFlipped]);

  useEffect(() => {
    enemyFlippedRef.current = enemyFlipped;
  }, [enemyFlipped]);

  useEffect(() => {
    enemyCountRef.current = enemyCount;
    resetQueueRef.current = true;
  }, [enemyCount]);

  useEffect(() => {
    isStartedRef.current = isStarted;
  }, [isStarted]);

  useEffect(() => {
    hasEnemyActorRef.current = enemyCharId !== "dummy";
    resetQueueRef.current = true;
  }, [enemyCharId]);

  // Preload player & enemy clips
  useEffect(() => {
    const byId = new Map(state.history.map((h) => [h.job_id, h]));
    return preloadClipMap(activeSlots, byId, clipsRef);
  }, [activeSlots, state.history]);

  useEffect(() => {
    if (enemyCharId === "dummy") {
      enemyClipsRef.current = {};
      return;
    }
    const byId = new Map(state.history.map((h) => [h.job_id, h]));
    return preloadClipMap(activeEnemySlots, byId, enemyClipsRef);
  }, [activeEnemySlots, enemyCharId, state.history]);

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
      if (k === "r" && !e.metaKey && !e.ctrlKey) {
        e.preventDefault();
        resetQueueRef.current = true;
        setIsStarted(false);
        return;
      }
      if (k === "enter" && !isStartedRef.current) {
        e.preventDefault();
        setIsStarted(true);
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

  // 60 FPS Combat + Arena Game Loop
  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    const ctx = canvas.getContext("2d");
    if (!ctx) return;

    let rafId = 0;
    let lastTime = performance.now();

    const player = {
      x: 180,
      y: GROUND_Y,
      vx: 0,
      vy: 0,
      facing: 1 as 1 | -1,
      grounded: true,
      hp: PLAYER_MAX_HP,
      action: "idle" as PlayerSlot,
      animTime: 0,
      attackLock: 0,
      attackDuration: 0,
      attackKind: "attack" as "attack" | "kick",
      attackHasHit: false,
      dashLock: 0,
      dashDuration: 0,
      dashCooldown: 0,
      hurtLock: 0,
      hurtDuration: 0,
      flash: 0,
    };
    const prevKeys = { attack: false, kick: false, dash: false };

    interface EnemyEntity {
      id: number;
      x: number;
      y: number;
      vx: number;
      facing: 1 | -1;
      hp: number;
      maxHp: number;
      speed: number;
      action: EnemySlot;
      animTime: number;
      attackLock: number;
      attackHasHit: boolean;
      attackCooldown: number;
      hurtLock: number;
      flash: number;
      wobble: number;
      hits: number;
    }

    const spawnEnemies = (count: number, waveNum: number): EnemyEntity[] => {
      const spawns = [640, 725, 90];
      const baseHp = ENEMY_MAX_HP + (waveNum - 1) * 20;
      return Array.from({ length: count }).map((_, idx) => ({
        id: idx,
        x: spawns[idx % spawns.length],
        y: GROUND_Y,
        vx: 0,
        facing: idx === 2 ? 1 : -1,
        hp: baseHp,
        maxHp: baseHp,
        speed: 74 + (idx % 3) * 14,
        action: "idle" as EnemySlot,
        animTime: idx * 0.25,
        attackLock: 0,
        attackHasHit: false,
        attackCooldown: 0.9 + idx * 0.45,
        hurtLock: 0,
        flash: 0,
        wobble: 0,
        hits: 0,
      }));
    };

    let wave = 1;
    let totalKills = 0;
    let enemies: EnemyEntity[] = spawnEnemies(enemyCountRef.current, wave);

    const clouds = [
      { x: 90, y: 58, w: 68 },
      { x: 340, y: 42, w: 88 },
      { x: 610, y: 74, w: 64 },
    ];
    const particles: Particle[] = [];
    const pops: DamagePop[] = [];
    let hudTick = 0;

    const resetFight = (advanceWave = false) => {
      if (advanceWave) {
        wave += 1;
        player.hp = Math.min(PLAYER_MAX_HP, player.hp + 35);
      } else {
        wave = 1;
        totalKills = 0;
        player.hp = PLAYER_MAX_HP;
      }
      player.x = 260;
      player.y = GROUND_Y;
      player.vx = 0;
      player.vy = 0;
      player.facing = 1;
      player.grounded = true;
      player.action = "idle";
      player.animTime = 0;
      player.attackLock = 0;
      player.dashLock = 0;
      player.dashCooldown = 0;
      player.hurtLock = 0;
      player.flash = 0;

      const count = advanceWave
        ? Math.min(3, Math.max(enemyCountRef.current, wave))
        : enemyCountRef.current;
      enemies = spawnEnemies(count, wave);

      particles.length = 0;
      pops.length = 0;
    };

    const spawnHitFx = (
      x: number,
      y: number,
      text: string,
      color: string,
      sparkColors: string[]
    ) => {
      for (let i = 0; i < 12; i++) {
        const angle = (Math.PI * 2 * i) / 12 + Math.random() * 0.4;
        const spd = 70 + Math.random() * 140;
        particles.push({
          x,
          y,
          vx: Math.cos(angle) * spd,
          vy: Math.sin(angle) * spd - 40,
          life: 0.35 + Math.random() * 0.2,
          color: sparkColors[i % sparkColors.length],
          size: Math.random() > 0.5 ? 4 : 3,
        });
      }
      pops.push({
        x: x + (Math.random() * 16 - 8),
        y: y - 24,
        vy: -55,
        life: 0.8,
        text,
        color,
      });
    };

    const triggerPlayerAttack = (kind: "attack" | "kick") => {
      const lockDur = kind === "kick" ? 0.38 : 0.34;
      player.action = kind;
      player.attackKind = kind;
      player.animTime = 0;
      player.attackLock = lockDur;
      player.attackDuration = lockDur;
      player.attackHasHit = false;
    };

    const triggerPlayerDash = () => {
      const dashDur = 0.28;
      player.action = "dash";
      player.animTime = 0;
      player.dashLock = dashDur;
      player.dashDuration = dashDur;
      player.dashCooldown = 0.28;
      player.vx = player.facing * 500;
      for (let i = 0; i < 6; i++) {
        particles.push({
          x: player.x - player.facing * 12,
          y: player.y - 12 - Math.random() * 34,
          vx: -player.facing * (70 + Math.random() * 80),
          vy: -20 - Math.random() * 40,
          life: 0.25 + Math.random() * 0.15,
          color: i % 2 === 0 ? "#60a5fa" : "#e2e8f0",
          size: 4,
        });
      }
    };

    const drawPixelWorld = (dt: number) => {
      const skyBands = ["#cfe9ff", "#dff1ff", "#eef7ff", "#f8fbff"];
      const bandH = Math.ceil(GROUND_Y / skyBands.length);
      skyBands.forEach((col, i) => {
        ctx.fillStyle = col;
        ctx.fillRect(0, i * bandH, WORLD_W, bandH);
      });

      ctx.fillStyle = "#fde68a";
      ctx.fillRect(686, 36, 44, 44);
      ctx.fillStyle = "#fef08a";
      ctx.fillRect(692, 42, 32, 32);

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
    };

    const drawDummy = () => {
      const target = enemies[0];
      if (!target) return;
      const wobbleX = target.wobble > 0 ? Math.round(Math.sin(target.wobble * 48) * 5) : 0;
      const dx = target.x + wobbleX;
      const dy = GROUND_Y;
      ctx.fillStyle = "#18181b";
      ctx.fillRect(dx - 5, dy - 62, 10, 62);
      ctx.fillStyle = "#78350f";
      ctx.fillRect(dx - 3, dy - 60, 6, 60);
      ctx.fillStyle = "#18181b";
      ctx.fillRect(dx - 20, dy - 44, 40, 8);
      ctx.fillStyle = "#92400e";
      ctx.fillRect(dx - 18, dy - 42, 36, 4);
      ctx.fillStyle = "#18181b";
      ctx.fillRect(dx - 14, dy - 56, 28, 34);
      ctx.fillStyle = target.flash > 0 ? "#ffffff" : "#f59e0b";
      ctx.fillRect(dx - 12, dy - 54, 24, 30);
      if (target.flash <= 0) {
        ctx.fillStyle = "#ef4444";
        ctx.fillRect(dx - 6, dy - 46, 12, 12);
        ctx.fillStyle = "#ffffff";
        ctx.fillRect(dx - 2, dy - 42, 4, 4);
      }
      ctx.fillStyle = "#18181b";
      ctx.fillRect(dx - 10, dy - 72, 20, 16);
      ctx.fillStyle = target.flash > 0 ? "#ffffff" : "#fde68a";
      ctx.fillRect(dx - 8, dy - 70, 16, 12);
    };

    const drawSpriteActor = (
      x: number,
      y: number,
      facing: 1 | -1,
      clip: LoadedClip | undefined,
      animTime: number,
      holdLastFrame: boolean,
      manualInvert: boolean,
      scaleMultiplier: number,
      hp: number,
      maxHp: number,
      hpColor: string,
      overrideDuration?: number
    ): { idx: number; total: number } => {
      let curIdx = 0;
      let totalFrames = 1;
      let topY = y - 100;

      if (clip && clip.images.length > 0) {
        totalFrames = clip.images.length;
        const effectiveFps =
          overrideDuration && overrideDuration > 0
            ? totalFrames / overrideDuration
            : clip.fps;
        const rawIdx = Math.floor(animTime * effectiveFps);
        curIdx = holdLastFrame ? Math.min(totalFrames - 1, rawIdx) : rawIdx % totalFrames;
        const frameImg = clip.images[curIdx];
        if (frameImg && frameImg.complete && frameImg.naturalWidth > 0) {
          const drawH = Math.round(108 * scaleRef.current * scaleMultiplier);
          const drawW = Math.round((frameImg.naturalWidth / frameImg.naturalHeight) * drawH);
          const nativeDir = clip.facing === "left" ? -1 : 1;
          const needFlip = (facing !== nativeDir) !== manualInvert;
          const bottomPadOffset = Math.round(drawH * 0.085);
          topY = Math.round(y - drawH + bottomPadOffset);

          ctx.save();
          ctx.translate(Math.round(x), Math.round(y));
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
        ctx.fillStyle = hpColor;
        ctx.fillRect(Math.round(x - 16), Math.round(y - 48), 32, 48);
      }

      // Floating pixel HP bar above character
      const barW = 54;
      const barH = 7;
      const bx = Math.round(x - barW / 2);
      const by = Math.max(14, topY - 10);
      const pct = Math.max(0, Math.min(1, hp / maxHp));
      ctx.fillStyle = "#18181b";
      ctx.fillRect(bx - 1, by - 1, barW + 2, barH + 2);
      ctx.fillStyle = "#3f3f46";
      ctx.fillRect(bx, by, barW, barH);
      ctx.fillStyle = hpColor;
      ctx.fillRect(bx, by, Math.round(barW * pct), barH);

      return { idx: curIdx, total: totalFrames };
    };

    const tick = (now: number) => {
      const dt = Math.min(0.05, (now - lastTime) / 1000);
      lastTime = now;

      if (resetQueueRef.current) {
        resetQueueRef.current = false;
        resetFight(false);
      }
      if (nextWaveQueueRef.current) {
        nextWaveQueueRef.current = false;
        resetFight(true);
      }

      const keys = keysRef.current;
      const vAct = virtualActionRef.current;
      const moveLeft = Boolean(keys["a"] || keys["arrowleft"]);
      const moveRight = Boolean(keys["d"] || keys["arrowright"]);
      const wantJump = Boolean(keys["w"] || keys[" "] || keys["arrowup"] || vAct === "jump");
      const wantAttack = Boolean(keys["j"] || keys["z"] || vAct === "attack");
      const wantKick = Boolean(keys["u"] || vAct === "kick");
      const wantDash = Boolean(keys["l"] || keys["shift"] || vAct === "dash");
      const wantDefend = Boolean(keys["k"] || keys["x"] || vAct === "defense");

      if (vAct === "jump" || vAct === "attack" || vAct === "kick" || vAct === "dash") {
        virtualActionRef.current = null;
      }

      const justAttack = wantAttack && !prevKeys.attack;
      const justKick = wantKick && !prevKeys.kick;
      const justDash = wantDash && !prevKeys.dash;
      prevKeys.attack = wantAttack;
      prevKeys.kick = wantKick;
      prevKeys.dash = wantDash;

      if (player.dashCooldown > 0) {
        player.dashCooldown = Math.max(0, player.dashCooldown - dt);
      }

      const enemyIsActor = hasEnemyActorRef.current;
      const aliveEnemies = enemies.filter((e) => e.hp > 0);
      const anyEnemyAlive = !enemyIsActor || aliveEnemies.length > 0;
      const playerAlive = player.hp > 0;
      const fightStarted = isStartedRef.current;

      for (const en of enemies) {
        if (en.flash > 0) en.flash = Math.max(0, en.flash - dt);
        if (en.wobble > 0) en.wobble = Math.max(0, en.wobble - dt);
      }
      if (player.flash > 0) player.flash = Math.max(0, player.flash - dt);

      if (!fightStarted) {
        player.vx = 0;
        if (player.action !== "idle") {
          player.action = "idle";
          player.animTime = 0;
        }
        player.animTime += dt;
        for (const en of enemies) {
          en.vx = 0;
          if (en.action !== "idle") {
            en.action = "idle";
            en.animTime = 0;
          }
          if (enemyIsActor) en.animTime += dt;
        }
      } else {
        // --- PLAYER UPDATE ---
        if (!playerAlive) {
          player.vx *= 0.78;
          if (player.action !== "defeat") {
            player.action = "defeat";
            player.animTime = 0;
          }
        } else if (!anyEnemyAlive && enemyIsActor) {
          player.vx *= 0.78;
          if (player.action !== "victory") {
            player.action = "victory";
            player.animTime = 0;
          }
        } else if (player.hurtLock > 0) {
          player.hurtLock = Math.max(0, player.hurtLock - dt);
          player.vx *= 0.85;
          if (player.action !== "hurt") {
            player.action = "hurt";
            player.animTime = 0;
          }
        } else if (player.dashLock > 0) {
          player.dashLock = Math.max(0, player.dashLock - dt);
          player.vx = player.facing * 500;
          if (player.action !== "dash") {
            player.action = "dash";
            player.animTime = 0;
          }
        } else if (player.attackLock > 0) {
          player.attackLock = Math.max(0, player.attackLock - dt);
          player.vx *= 0.82;
          if (!player.attackHasHit && player.attackLock <= player.attackDuration * 0.72) {
            let hitAny = false;
            const isKickMove = player.attackKind === "kick";
            const reach = isKickMove ? 138 : 124;
            const kb = isKickMove ? 175 : 95;
            for (const en of enemies) {
              if (enemyIsActor && en.hp <= 0) continue;
              const dist = Math.abs(player.x - en.x);
              const facingEnemy = (en.x - player.x) * player.facing >= -24;
              if (dist < reach && facingEnemy) {
                hitAny = true;
                en.hits += 1;
                const isCrit = en.hits % 3 === 0;
                const baseDmg = isKickMove ? 20 : 15;
                const dmg = isCrit ? baseDmg + 14 : baseDmg;
                en.flash = 0.14;
                en.wobble = 0.35;
                if (enemyIsActor) {
                  en.hp = Math.max(0, en.hp - dmg);
                  en.vx = player.facing * kb;
                  if (en.hp <= 0) {
                    totalKills += 1;
                    en.action = "defeat";
                    en.animTime = 0;
                  } else {
                    en.hurtLock = 0.36;
                    en.action = "hurt";
                    en.animTime = 0;
                  }
                }
                spawnHitFx(
                  en.x,
                  en.y - 46,
                  isCrit ? `CRIT -${dmg}` : isKickMove ? `KICK -${dmg}` : `-${dmg}`,
                  isCrit ? "#f59e0b" : isKickMove ? "#3b82f6" : "#ef4444",
                  isCrit ? ["#facc15", "#fb923c", "#ffffff"] : ["#38bdf8", "#34d399", "#ffffff"]
                );
              }
            }
            if (hitAny) {
              player.attackHasHit = true;
            }
          }
          // Allow snappy dash-cancel or combo/spam punch & kick during recovery frames
          if (justDash && player.dashCooldown <= 0) {
            if (moveLeft && !moveRight) player.facing = -1;
            else if (moveRight && !moveLeft) player.facing = 1;
            triggerPlayerDash();
          } else if (justKick && player.attackLock < player.attackDuration * 0.55) {
            triggerPlayerAttack("kick");
          } else if (justAttack && player.attackLock < player.attackDuration * 0.55) {
            triggerPlayerAttack("attack");
          }
        } else if (wantDash && player.dashCooldown <= 0) {
          if (moveLeft && !moveRight) player.facing = -1;
          else if (moveRight && !moveLeft) player.facing = 1;
          triggerPlayerDash();
        } else if (wantKick) {
          triggerPlayerAttack("kick");
        } else if (wantAttack) {
          triggerPlayerAttack("attack");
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

          const nextAction: PlayerSlot = !player.grounded
            ? "jump"
            : Math.abs(player.vx) > 15
              ? "walk"
              : "idle";
          if (player.action !== nextAction) {
            player.action = nextAction;
            player.animTime = 0;
          }
        }

        // Player physics + platform collision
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

        // --- MULTI-ENEMY AI UPDATE ---
        if (enemyIsActor) {
          for (let i = 0; i < enemies.length; i++) {
            const en = enemies[i];
            if (en.hp <= 0) {
              en.vx *= 0.75;
              if (en.action !== "defeat") {
                en.action = "defeat";
                en.animTime = 0;
              }
            } else if (!playerAlive) {
              en.vx = 0;
              if (en.action !== "victory") {
                en.action = "victory";
                en.animTime = 0;
              }
            } else if (en.hurtLock > 0) {
              en.hurtLock = Math.max(0, en.hurtLock - dt);
              en.vx *= 0.82;
              if (en.action !== "hurt") {
                en.action = "hurt";
                en.animTime = 0;
              }
            } else if (en.attackLock > 0) {
              en.attackLock = Math.max(0, en.attackLock - dt);
              en.vx *= 0.78;
              if (!en.attackHasHit && en.attackLock < 0.36) {
                en.attackHasHit = true;
                const dist = Math.abs(player.x - en.x);
                const playerSameHeight = Math.abs(player.y - GROUND_Y) < 42;
                if (dist < 118 && playerSameHeight && player.dashLock <= 0) {
                  const isGuarding = player.action === "defense";
                  const dmg = isGuarding ? 3 : 15;
                  player.hp = Math.max(0, player.hp - dmg);
                  player.flash = 0.14;
                  player.vx = en.facing * (isGuarding ? 55 : 135);
                  if (!isGuarding && player.hp > 0) {
                    player.hurtLock = 0.36;
                    player.hurtDuration = 0.36;
                    player.action = "hurt";
                    player.animTime = 0;
                  }
                  spawnHitFx(
                    player.x,
                    player.y - 44,
                    isGuarding ? `BLOCK -${dmg}` : `-${dmg}`,
                    isGuarding ? "#38bdf8" : "#ef4444",
                    isGuarding ? ["#38bdf8", "#93c5fd", "#ffffff"] : ["#ef4444", "#fb923c", "#ffffff"]
                  );
                }
              }
            } else {
              if (en.attackCooldown > 0) {
                en.attackCooldown = Math.max(0, en.attackCooldown - dt);
              }
              const dx = player.x - en.x;
              const absDx = Math.abs(dx);
              en.facing = dx >= 0 ? 1 : -1;

              if (absDx <= 96 && en.attackCooldown <= 0) {
                const clip = enemyClipsRef.current.attack ?? enemyClipsRef.current.idle;
                const dur = clip ? clip.images.length / Math.max(4, clip.fps) : 0.65;
                en.action = "attack";
                en.animTime = 0;
                en.attackLock = Math.max(0.55, Math.min(1.0, dur));
                en.attackCooldown = 1.55 + (i % 2) * 0.35;
                en.attackHasHit = false;
                en.vx = 0;
              } else if (absDx > 84) {
                en.vx = en.facing * en.speed;
                // Gentle separation so multiple enemies don't stack identically on 1 pixel
                for (let j = 0; j < enemies.length; j++) {
                  if (i === j || enemies[j].hp <= 0) continue;
                  const gap = en.x - enemies[j].x;
                  if (Math.abs(gap) < 54) {
                    en.vx += (gap >= 0 ? 1 : -1) * 48;
                  }
                }
                if (en.action !== "walk") {
                  en.action = "walk";
                  en.animTime = 0;
                }
              } else {
                en.vx = 0;
                if (en.action !== "idle") {
                  en.action = "idle";
                  en.animTime = 0;
                }
              }
            }

            en.x = Math.max(48, Math.min(WORLD_W - 48, en.x + en.vx * dt));
            en.animTime += dt;
          }
        }
      }

      // --- RENDER WORLD & ACTORS ---
      ctx.imageSmoothingEnabled = false;
      drawPixelWorld(dt);

      if (enemyIsActor) {
        for (const en of enemies) {
          const eClip =
            enemyClipsRef.current[en.action] ??
            enemyClipsRef.current.walk ??
            enemyClipsRef.current.idle ??
            Object.values(enemyClipsRef.current)[0];
          drawSpriteActor(
            en.x,
            en.y,
            en.facing,
            eClip,
            en.animTime,
            en.action === "attack" || en.action === "defeat" || en.action === "hurt",
            Boolean(enemyFlippedRef.current[en.action]),
            1.22,
            en.hp,
            en.maxHp,
            "#ef4444"
          );
        }
      } else {
        drawDummy();
      }

      const pClip =
        clipsRef.current[player.action] ??
        clipsRef.current.idle ??
        Object.values(clipsRef.current)[0];
      const pOverrideDur =
        player.action === "dash"
          ? player.dashDuration
          : player.action === "attack" || player.action === "kick"
            ? player.attackDuration
            : player.action === "hurt"
              ? player.hurtDuration
              : undefined;
      const pFrameInfo = drawSpriteActor(
        player.x,
        player.y,
        player.facing,
        pClip,
        player.animTime,
        player.action === "attack" ||
          player.action === "kick" ||
          player.action === "dash" ||
          player.action === "defeat" ||
          player.action === "hurt",
        Boolean(flippedRef.current[player.action]),
        1.0,
        player.hp,
        PLAYER_MAX_HP,
        "#22c55e",
        pOverrideDur
      );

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

      // Victory / Defeat Arcade Banner Overlay
      const outcome: "fighting" | "victory" | "defeat" = !playerAlive
        ? "defeat"
        : enemyIsActor && !anyEnemyAlive
          ? "victory"
          : "fighting";

      if (outcome !== "fighting") {
        ctx.fillStyle = "rgba(24, 24, 27, 0.78)";
        ctx.fillRect(WORLD_W / 2 - 195, 76, 390, 74);
        ctx.strokeStyle = outcome === "victory" ? "#22c55e" : "#ef4444";
        ctx.lineWidth = 3;
        ctx.strokeRect(WORLD_W / 2 - 195, 76, 390, 74);
        ctx.font = "bold 22px monospace";
        ctx.fillStyle = outcome === "victory" ? "#4ade80" : "#f87171";
        ctx.fillText(
          outcome === "victory" ? `WAVE ${wave} CLEAR!` : "DEFEAT!",
          WORLD_W / 2,
          108
        );
        ctx.font = "bold 12px monospace";
        ctx.fillStyle = "#ffffff";
        ctx.fillText(
          outcome === "victory"
            ? "Click Next Wave above or press R to reset"
            : "Press R or click Reset to try again",
          WORLD_W / 2,
          132
        );
      }

      hudTick += dt;
      if (hudTick > 0.08) {
        hudTick = 0;
        const hpSum = enemies.reduce((acc, e) => acc + e.hp, 0);
        const hpMaxSum = enemies.reduce((acc, e) => acc + e.maxHp, 0);
        const hitSum = enemies.reduce((acc, e) => acc + e.hits, 0);
        setHudState({
          action: player.action,
          frame: pFrameInfo.idx + 1,
          total: pFrameInfo.total,
          playerHp: player.hp,
          enemyHpTotal: hpSum,
          enemyHpMax: Math.max(1, hpMaxSum),
          enemiesAlive: enemies.filter((e) => e.hp > 0).length,
          enemiesTotal: enemies.length,
          wave,
          kills: totalKills,
          outcome,
          hits: hitSum,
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
          Generate at least one sprite sheet in Studio mode first, then switch back to Sandbox to battle in the pixel arena.
        </p>
      </section>
    );
  }

  return (
    <div className="grid grid-cols-1 items-start gap-5 lg:grid-cols-[minmax(0,1fr)_330px]">
      <section
        className={
          isFullscreen
            ? "fixed inset-0 z-50 flex flex-col bg-[#18181b]"
            : "pixel-card overflow-hidden rounded-lg"
        }
      >
        <div className="flex flex-wrap items-center justify-between gap-3 border-b-[1.5px] border-[var(--border-ink)] bg-[var(--bg-surface)] px-4 py-2.5">
          <div className="flex flex-wrap items-center gap-3">
            <div className="flex items-center gap-1.5">
              <span className="font-pixel rounded-[3px] bg-[#16a34a] px-1.5 py-0.5 text-[9px] text-white">
                P1
              </span>
              <div className="h-2.5 w-24 overflow-hidden rounded-[2px] border border-[#18181b] bg-[#eceae2]">
                <div
                  className="h-full bg-[#22c55e] transition-all"
                  style={{ width: `${Math.max(0, (hudState.playerHp / PLAYER_MAX_HP) * 100)}%` }}
                />
              </div>
              <span className="font-mono text-[11.5px] font-semibold text-[#18181b]">
                {hudState.playerHp}/{PLAYER_MAX_HP}
              </span>
            </div>

            {enemyCharId !== "dummy" ? (
              <div className="flex items-center gap-2">
                <div className="flex items-center gap-1.5">
                  <span className="font-pixel rounded-[3px] bg-[#dc2626] px-1.5 py-0.5 text-[9px] text-white">
                    {enemyCharObj?.name.slice(0, 6).toUpperCase() ?? "ENEMY"} ×{hudState.enemiesAlive}
                  </span>
                  <div className="h-2.5 w-24 overflow-hidden rounded-[2px] border border-[#18181b] bg-[#eceae2]">
                    <div
                      className="h-full bg-[#ef4444] transition-all"
                      style={{
                        width: `${Math.max(0, (hudState.enemyHpTotal / hudState.enemyHpMax) * 100)}%`,
                      }}
                    />
                  </div>
                  <span className="font-mono text-[11.5px] font-semibold text-[#18181b]">
                    {hudState.enemyHpTotal}/{hudState.enemyHpMax}
                  </span>
                </div>
                <span className="font-pixel rounded-[3px] border border-[#18181b] bg-[#eceae2] px-1.5 py-0.5 text-[9px] text-[#18181b]">
                  W{hudState.wave} · {hudState.kills} KO
                </span>
              </div>
            ) : (
              <span className="font-mono text-[11.5px] text-[var(--ink-secondary)]">
                Dummy hits: {hudState.hits}
              </span>
            )}
          </div>

          <div className="flex flex-wrap items-center gap-2 font-mono text-[11.5px] text-[var(--ink-secondary)]">
            <label className="flex items-center gap-1.5">
              <span>Size</span>
              <input
                type="range"
                min={0.75}
                max={1.8}
                step={0.05}
                value={spriteScale}
                onChange={(e) => setSpriteScale(Number(e.target.value))}
                className="w-16 accent-[var(--accent-primary)]"
              />
            </label>
            {hudState.outcome === "victory" && enemyCharId !== "dummy" ? (
              <button
                type="button"
                onClick={() => {
                  nextWaveQueueRef.current = true;
                  setIsStarted(true);
                }}
                className="rounded border-[1.5px] border-[#18181b] bg-[#2563eb] px-2.5 py-1 font-sans text-[11.5px] font-semibold text-white hover:bg-[#1d4ed8]"
              >
                Next Wave →
              </button>
            ) : null}
            <button
              type="button"
              onClick={() => setIsStarted((prev) => !prev)}
              className={
                isStarted
                  ? "rounded border-[1.5px] border-[#18181b] bg-[#fffbeb] px-2.5 py-1 font-sans text-[11.5px] font-semibold text-[#92400e] hover:bg-[#fef3c7]"
                  : "rounded border-[1.5px] border-[#18181b] bg-[#16a34a] px-2.5 py-1 font-sans text-[11.5px] font-semibold text-white hover:bg-[#15803d]"
              }
            >
              {isStarted ? "Pause" : "▶ Start"}
            </button>
            <button
              type="button"
              onClick={() => {
                resetQueueRef.current = true;
                setIsStarted(false);
              }}
              className="rounded border-[1.5px] border-[#18181b] bg-white px-2.5 py-1 font-sans text-[11.5px] font-semibold text-[#18181b] hover:bg-[#eceae2]"
            >
              Reset (R)
            </button>
            <button
              type="button"
              onClick={() => setIsFullscreen((prev) => !prev)}
              className={
                isFullscreen
                  ? "rounded border-[1.5px] border-[#18181b] bg-[#18181b] px-2.5 py-1 font-sans text-[11.5px] font-semibold text-white"
                  : "rounded border-[1.5px] border-[#18181b] bg-white px-2.5 py-1 font-sans text-[11.5px] font-semibold text-[#18181b] hover:bg-[#eceae2]"
              }
            >
              {isFullscreen ? "Exit (Esc)" : "Fullscreen (F)"}
            </button>
          </div>
        </div>

        <div
          className={
            isFullscreen
              ? "relative flex min-h-0 flex-1 items-center justify-center overflow-hidden bg-[#18181b]"
              : "relative bg-[#cfe9ff]"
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
          {!isStarted ? (
            <div className="absolute inset-0 flex flex-col items-center justify-center bg-black/25 p-4 text-center">
              <div className="rounded-lg border-[1.5px] border-[#18181b] bg-white px-6 py-4 shadow-[4px_4px_0px_#18181b]">
                <p className="font-pixel text-[13px] font-bold text-[#18181b]">
                  {enemyCharId !== "dummy"
                    ? `READY: P1 VS ${enemyCharObj?.name.toUpperCase() ?? "ENEMY"}`
                    : "SANDBOX ARENA READY"}
                </p>
                <p className="mt-1 text-[12px] text-[#57534e]">
                  Check your animation bindings on the right, then press Start.
                </p>
                <button
                  type="button"
                  onClick={() => setIsStarted(true)}
                  className="font-pixel mt-3 rounded-md border-[1.5px] border-[#18181b] bg-[#16a34a] px-5 py-2 text-[12px] font-bold text-white shadow-[2px_2px_0px_#18181b] hover:bg-[#15803d]"
                >
                  ▶ START FIGHT (ENTER)
                </button>
              </div>
            </div>
          ) : null}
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
              U
            </span>
            <span>Kick</span>
            <span className="rounded border border-[var(--border-ink)] bg-white px-2 py-0.5 font-mono text-[11px] font-semibold text-[var(--ink-primary)] shadow-[1px_1px_0px_#18181b]">
              Shift/L
            </span>
            <span>Dash</span>
            <span className="rounded border border-[var(--border-ink)] bg-white px-2 py-0.5 font-mono text-[11px] font-semibold text-[var(--ink-primary)] shadow-[1px_1px_0px_#18181b]">
              K
            </span>
            <span>Guard</span>
          </div>

          <div className="flex flex-wrap items-center gap-1.5">
            <button
              type="button"
              onClick={() => {
                virtualActionRef.current = "dash";
              }}
              className="rounded border-[1.5px] border-[#18181b] bg-white px-2.5 py-1 text-[11.5px] font-semibold text-[#18181b] hover:bg-[#eceae2]"
            >
              Dash
            </button>
            <button
              type="button"
              onClick={() => {
                virtualActionRef.current = "jump";
              }}
              className="rounded border-[1.5px] border-[#18181b] bg-white px-2.5 py-1 text-[11.5px] font-semibold text-[#18181b] hover:bg-[#eceae2]"
            >
              Jump
            </button>
            <button
              type="button"
              onClick={() => {
                virtualActionRef.current = "attack";
              }}
              className="rounded border-[1.5px] border-[#18181b] bg-[#2563eb] px-2.5 py-1 text-[11.5px] font-semibold text-white hover:bg-[#1d4ed8]"
            >
              Attack
            </button>
            <button
              type="button"
              onClick={() => {
                virtualActionRef.current = "kick";
              }}
              className="rounded border-[1.5px] border-[#18181b] bg-[#18181b] px-2.5 py-1 text-[11.5px] font-semibold text-white hover:bg-[#27272a]"
            >
              Kick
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
              className="rounded border-[1.5px] border-[#18181b] bg-white px-2.5 py-1 text-[11.5px] font-semibold text-[#18181b] hover:bg-[#eceae2]"
            >
              Guard
            </button>
          </div>
        </div>
      </section>

      <aside className="pixel-card flex flex-col gap-3 rounded-lg p-4">
        <div className="flex items-center justify-between gap-2">
          <div className="flex items-center gap-2">
            <span className="font-pixel rounded-[3px] bg-[var(--ink-primary)] px-1.5 py-0.5 text-[9px] text-white">
              RIG
            </span>
            <h2 className="text-[14px] font-semibold text-[var(--ink-primary)]">
              Combat Bindings
            </h2>
          </div>
          <div className="inline-flex rounded-md border border-[var(--border-hairline)] bg-[var(--bg-subtle)] p-0.5 text-[11.5px]">
            <button
              type="button"
              onClick={() => setRigTab("player")}
              className={`rounded-[4px] px-2 py-0.5 font-semibold ${
                rigTab === "player"
                  ? "border border-[#18181b] bg-white text-[#18181b]"
                  : "text-[var(--ink-secondary)]"
              }`}
            >
              Player
            </button>
            <button
              type="button"
              onClick={() => setRigTab("enemy")}
              className={`rounded-[4px] px-2 py-0.5 font-semibold ${
                rigTab === "enemy"
                  ? "border border-[#18181b] bg-white text-[#18181b]"
                  : "text-[var(--ink-secondary)]"
              }`}
            >
              Enemy
            </button>
          </div>
        </div>

        {rigTab === "player" ? (
          <>
            {state.characters.length > 0 ? (
              <div>
                <label
                  htmlFor="sandbox-char"
                  className="mb-1 block text-[12px] font-medium text-[var(--ink-secondary)]"
                >
                  Player character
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

            <div className="flex flex-col gap-2">
              {PLAYER_SLOTS.map((slot) => (
                <div key={slot.id}>
                  <div className="mb-0.5 flex items-center justify-between">
                    <label
                      htmlFor={`slot-${slot.id}`}
                      className="text-[11.5px] font-semibold text-[var(--ink-primary)]"
                    >
                      {slot.label}
                    </label>
                    <span className="font-mono text-[10px] text-[var(--ink-secondary)]">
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
                      className="min-w-0 flex-1 rounded-md border border-[var(--border-hairline)] bg-[var(--bg-canvas)] px-2 py-1 text-[11.5px] text-[var(--ink-primary)] outline-none focus:border-[var(--accent-primary)]"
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
                      className={`shrink-0 rounded-md border px-2 py-1 font-mono text-[11px] font-semibold transition-colors ${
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
          </>
        ) : (
          <>
            <div>
              <label
                htmlFor="sandbox-enemy"
                className="mb-1 block text-[12px] font-medium text-[var(--ink-secondary)]"
              >
                Enemy / Boss character
              </label>
              <select
                id="sandbox-enemy"
                value={enemyCharId}
                onChange={(e) => {
                  setEnemyCharId(e.target.value);
                  setEnemyOverrides({});
                  setIsStarted(false);
                }}
                className="w-full rounded-md border border-[var(--border-hairline)] bg-[var(--bg-canvas)] px-2.5 py-1.5 text-[12.5px] text-[var(--ink-primary)] outline-none focus:border-[var(--accent-primary)]"
              >
                <option value="dummy">Training Dummy (Passive)</option>
                {state.characters.map((c) => (
                  <option key={c.character_id} value={c.character_id}>
                    {c.name} ({c.animation_count} anims)
                  </option>
                ))}
              </select>
            </div>

            {enemyCharId !== "dummy" ? (
              <>
                <div>
                  <span className="mb-1 block text-[12px] font-medium text-[var(--ink-secondary)]">
                    Enemies in arena
                  </span>
                  <div className="grid grid-cols-3 rounded-md border border-[var(--border-hairline)] bg-[var(--bg-subtle)] p-0.5">
                    {([1, 2, 3] as const).map((cnt) => (
                      <button
                        key={cnt}
                        type="button"
                        onClick={() => {
                          setEnemyCount(cnt);
                          setIsStarted(false);
                        }}
                        className={`rounded-[4px] py-1 font-mono text-[11.5px] font-semibold ${
                          enemyCount === cnt
                            ? "border border-[#18181b] bg-white text-[#18181b]"
                            : "text-[var(--ink-secondary)]"
                        }`}
                      >
                        {cnt} {cnt === 1 ? "Enemy" : "Enemies"}
                      </button>
                    ))}
                  </div>
                </div>

                <div className="flex flex-col gap-2">
                {ENEMY_SLOTS.map((slot) => (
                  <div key={slot.id}>
                    <label
                      htmlFor={`enemy-slot-${slot.id}`}
                      className="mb-0.5 block text-[11.5px] font-semibold text-[var(--ink-primary)]"
                    >
                      {slot.label}
                    </label>
                    <div className="flex items-center gap-1.5">
                      <select
                        id={`enemy-slot-${slot.id}`}
                        value={activeEnemySlots[slot.id]}
                        onChange={(e) =>
                          setEnemyOverrides((prev) => ({
                            ...prev,
                            [slot.id]: e.target.value,
                          }))
                        }
                        className="min-w-0 flex-1 rounded-md border border-[var(--border-hairline)] bg-[var(--bg-canvas)] px-2 py-1 text-[11.5px] text-[var(--ink-primary)] outline-none focus:border-[var(--accent-primary)]"
                      >
                        {enemyPool.map((item) => (
                          <option key={item.job_id} value={item.job_id}>
                            {item.label} ({item.frame_count}F · {item.facing})
                          </option>
                        ))}
                      </select>
                      <button
                        type="button"
                        title="Invert enemy horizontal facing"
                        onClick={() =>
                          setEnemyFlipped((prev) => ({
                            ...prev,
                            [slot.id]: !prev[slot.id],
                          }))
                        }
                        className={`shrink-0 rounded-md border px-2 py-1 font-mono text-[11px] font-semibold transition-colors ${
                          enemyFlipped[slot.id]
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
              </>
            ) : (
              <p className="rounded-md border border-[var(--border-hairline)] bg-[var(--bg-canvas)] p-2.5 text-[11.5px] text-[var(--ink-secondary)]">
                Select a saved enemy character (like Mossy Rune Rock Golem) above to enable Enemy AI walking, attacking, hurt, and defeat!
              </p>
            )}
          </>
        )}
      </aside>
    </div>
  );
}
