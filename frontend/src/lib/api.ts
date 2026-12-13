export const API_BASE =
  process.env.NEXT_PUBLIC_API_URL ?? "http://127.0.0.1:8000";

export interface ModelOption {
  id: string;
  label: string;
  provider: string;
  cost_usd: number;
  recommended: boolean;
  note: string;
}

export type BodyType = "auto" | "non_humanoid";
export type FrameCountOption = 8 | 12 | 16;
export type PresetCategory = "general" | "non_humanoid" | "weapon" | "pet";

export interface AnimationPreset {
  id: string;
  label: string;
  category: PresetCategory;
  requires?: string | null;
  prompt: string;
}

export interface HealthResponse {
  status: string;
  together_configured: boolean;
  gemini_configured: boolean;
  fal_configured: boolean;
}

export interface CharacterRecord {
  character_id: string;
  name: string;
  body_type: BodyType;
  image_filename: string;
  image_url: string;
  created_at: string;
  animation_count: number;
}

export interface GenerateResult {
  job_id: string;
  created_at: string;
  character_id?: string | null;
  character_name?: string | null;
  label: string;
  prompt: string;
  model: string;
  provider: string;
  facing: "right" | "left" | "front";
  body_type?: BodyType;
  fps: number;
  frame_count: number;
  elapsed_seconds: number;
  cost_usd?: number;
  cached?: boolean;
  source?: "api" | "cache" | "mirror";
  reference_filename: string;
  reference_url: string;
  preview_gif_url: string;
  contact_sheet_url: string;
  spritesheet_url: string;
  spritesheet_json_url: string;
  raw_sheet_url: string;
  frame_urls: string[];
}

export const FALLBACK_MODELS: ModelOption[] = [
  {
    id: "google/flash-image-2.5",
    label: "Gemini 2.5 Flash Image",
    provider: "together",
    cost_usd: 0.039,
    recommended: true,
    note: "Best balance of cost and 8-frame consistency",
  },
  {
    id: "google/flash-image-3.1",
    label: "Gemini 3.1 Flash Image",
    provider: "together",
    cost_usd: 0.047,
    recommended: false,
    note: "Highest detail and expressive pixel arcs",
  },
  {
    id: "openai/gpt-image-2",
    label: "GPT Image 2",
    provider: "together",
    cost_usd: 0.053,
    recommended: false,
    note: "Strong frame-by-frame pose adherence",
  },
  {
    id: "ByteDance-Seed/Seedream-4.0",
    label: "Seedream 4.0",
    provider: "together",
    cost_usd: 0.03,
    recommended: false,
    note: "Lower cost, crisp pixel style",
  },
  {
    id: "black-forest-labs/FLUX.2-dev",
    label: "FLUX.2 Dev",
    provider: "together",
    cost_usd: 0.015,
    recommended: false,
    note: "Cheapest draft model",
  },
];

export const FALLBACK_PRESETS: AnimationPreset[] = [
  {
    id: "idle",
    label: "Idle",
    category: "general",
    requires: null,
    prompt:
      "subtle 8-frame breathing idle animation loop: Frame 1-2 neutral relaxed stance, Frame 3-4 gentle chest rise and shoulder lift inhale, Frame 5-6 soft exhale settle with slight hair or cloth sway, Frame 7-8 smooth return to neutral stance, feet planted steadily",
  },
  {
    id: "walk",
    label: "Walk",
    category: "general",
    requires: null,
    prompt:
      "smooth 8-frame casual side-view walking cycle: Frame 1 right foot forward heel strike, Frame 2 down weight shift, Frame 3 passing leg stride, Frame 4 push-off high point, Frame 5 left foot forward heel strike, Frame 6 down weight shift, Frame 7 passing leg stride, Frame 8 push-off back to loop",
  },
  {
    id: "run",
    label: "Run",
    category: "general",
    requires: null,
    prompt:
      "energetic 8-frame side-view running cycle with forward torso lean: Frame 1 left leg forward stride, Frame 2 down squash, Frame 3 passing stride, Frame 4 airborne push-off, Frame 5 right leg forward stride, Frame 6 down squash, Frame 7 passing stride, Frame 8 airborne push-off",
  },
  {
    id: "jump",
    label: "Jump",
    category: "general",
    requires: null,
    prompt:
      "8-frame side-view jump sequence: Frame 1 standing ready, Frame 2 deep crouch anticipation, Frame 3 upward launch stretch, Frame 4-5 high airborne jump apex with knees tucked, Frame 6 descending pose, Frame 7 landing squash absorb, Frame 8 recover standing",
  },
  {
    id: "sword_slash",
    label: "Sword slash",
    category: "weapon",
    requires: "Character holding a sword or melee weapon",
    prompt:
      "Frame 1 ready stance with sword, Frame 2-3 draw sword overhead wind-up, Frame 4-6 dynamic forward lunge sword slash with bright pixel slash arc, Frame 7-8 recovery back to ready stance",
  },
];

export function assetUrl(path: string): string {
  if (path.startsWith("http://") || path.startsWith("https://")) {
    return path;
  }
  return `${API_BASE}${path}`;
}

export async function fetchStudioBootstrap(): Promise<{
  health: HealthResponse | null;
  models: ModelOption[];
  presets: AnimationPreset[];
  characters: CharacterRecord[];
  history: GenerateResult[];
  totalCostUsd: number;
}> {
  try {
    const [healthRes, configRes, charsRes, historyRes] = await Promise.all([
      fetch(`${API_BASE}/api/health`),
      fetch(`${API_BASE}/api/config`),
      fetch(`${API_BASE}/api/characters`),
      fetch(`${API_BASE}/api/history?limit=50`),
    ]);
    const health = healthRes.ok ? ((await healthRes.json()) as HealthResponse) : null;
    const cfg = configRes.ok
      ? ((await configRes.json()) as {
          models?: ModelOption[];
          presets?: AnimationPreset[];
        })
      : null;
    const chars = charsRes.ok
      ? ((await charsRes.json()) as { items?: CharacterRecord[] })
      : null;
    const hist = historyRes.ok
      ? ((await historyRes.json()) as {
          items?: GenerateResult[];
          total_cost_usd?: number;
        })
      : null;
    return {
      health,
      models: cfg?.models?.length ? cfg.models : FALLBACK_MODELS,
      presets: cfg?.presets?.length ? cfg.presets : FALLBACK_PRESETS,
      characters: chars?.items ?? [],
      history: hist?.items ?? [],
      totalCostUsd: hist?.total_cost_usd ?? 0,
    };
  } catch {
    return {
      health: null,
      models: FALLBACK_MODELS,
      presets: FALLBACK_PRESETS,
      characters: [],
      history: [],
      totalCostUsd: 0,
    };
  }
}

export async function createCharacterRecord(params: {
  name: string;
  bodyType: BodyType;
  file: File;
}): Promise<CharacterRecord> {
  const form = new FormData();
  form.append("name", params.name);
  form.append("body_type", params.bodyType);
  form.append("image", params.file);
  const res = await fetch(`${API_BASE}/api/characters`, {
    method: "POST",
    body: form,
  });
  if (!res.ok) {
    throw new Error(`Failed to save character (${res.status})`);
  }
  return (await res.json()) as CharacterRecord;
}

export async function deleteCharacterRecord(characterId: string): Promise<boolean> {
  const res = await fetch(`${API_BASE}/api/characters/${encodeURIComponent(characterId)}`, {
    method: "DELETE",
  });
  return res.ok;
}

export function characterPackageUrl(characterId: string): string {
  return `${API_BASE}/api/characters/${encodeURIComponent(characterId)}/package.zip`;
}

export async function mirrorHistoryRecord(jobId: string): Promise<GenerateResult> {
  const res = await fetch(`${API_BASE}/api/history/${encodeURIComponent(jobId)}/mirror`, {
    method: "POST",
  });
  if (!res.ok) {
    throw new Error(`Mirror failed (${res.status})`);
  }
  return (await res.json()) as GenerateResult;
}

export async function flipHistoryInPlace(jobId: string): Promise<GenerateResult> {
  const res = await fetch(`${API_BASE}/api/history/${encodeURIComponent(jobId)}/flip`, {
    method: "POST",
  });
  if (!res.ok) {
    throw new Error(`Flip failed (${res.status})`);
  }
  return (await res.json()) as GenerateResult;
}

export async function updateHistoryFps(jobId: string, fps: number): Promise<GenerateResult> {
  const res = await fetch(`${API_BASE}/api/history/${encodeURIComponent(jobId)}/fps`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ fps }),
  });
  if (!res.ok) {
    throw new Error(`Update FPS failed (${res.status})`);
  }
  return (await res.json()) as GenerateResult;
}

export async function deleteHistoryRecord(jobId: string): Promise<boolean> {
  const res = await fetch(`${API_BASE}/api/history/${encodeURIComponent(jobId)}`, {
    method: "DELETE",
  });
  return res.ok;
}

export async function requestSpriteGeneration(params: {
  file?: File | null;
  characterId?: string | null;
  prompt: string;
  model: string;
  provider: string;
  facing: "right" | "left" | "front";
  bodyType: BodyType;
  fps: number;
  frameCount: FrameCountOption;
  label: string;
  forceRegenerate?: boolean;
}): Promise<GenerateResult> {
  const form = new FormData();
  if (params.file) {
    form.append("image", params.file);
  }
  if (params.characterId) {
    form.append("character_id", params.characterId);
  }
  form.append("prompt", params.prompt);
  form.append("model", params.model);
  form.append("provider", params.provider);
  form.append("facing", params.facing);
  form.append("body_type", params.bodyType);
  form.append("fps", String(params.fps));
  form.append("frame_count", String(params.frameCount));
  form.append("label", params.label);
  if (params.forceRegenerate) {
    form.append("force_regenerate", "true");
  }

  const res = await fetch(`${API_BASE}/api/generate`, {
    method: "POST",
    body: form,
  });
  if (!res.ok) {
    let detail = `Request failed (${res.status})`;
    try {
      const err = (await res.json()) as { detail?: string };
      if (err.detail) detail = err.detail;
    } catch {
      // keep default detail
    }
    throw new Error(detail);
  }
  return (await res.json()) as GenerateResult;
}
