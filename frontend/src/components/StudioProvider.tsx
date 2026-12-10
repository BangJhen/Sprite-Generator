"use client";

import {
  createContext,
  use,
  useCallback,
  useEffect,
  useMemo,
  useRef,
  useState,
} from "react";
import {
  assetUrl,
  deleteHistoryRecord,
  FALLBACK_MODELS,
  FALLBACK_PRESETS,
  fetchStudioBootstrap,
  mirrorHistoryRecord,
  requestSpriteGeneration,
  type AnimationPreset,
  type BodyType,
  type FrameCountOption,
  type GenerateResult,
  type HealthResponse,
  type ModelOption,
} from "@/lib/api";

export type FacingDirection = "right" | "left" | "front";

interface StudioState {
  file: File | null;
  previewUrl: string | null;
  prompt: string;
  activePresetId: string | null;
  modelId: string;
  facing: FacingDirection;
  bodyType: BodyType;
  fps: number;
  frameCount: FrameCountOption;
  isGenerating: boolean;
  isMirroring: boolean;
  elapsedSeconds: number;
  error: string | null;
  result: GenerateResult | null;
  history: GenerateResult[];
  totalCostUsd: number;
}

interface StudioActions {
  selectFile: (file: File | null) => void;
  setPrompt: (value: string) => void;
  applyPreset: (preset: AnimationPreset) => void;
  setModelId: (id: string) => void;
  setFacing: (dir: FacingDirection) => void;
  setBodyType: (bodyType: BodyType) => void;
  setFps: (fps: number) => void;
  setFrameCount: (count: FrameCountOption) => void;
  generate: () => Promise<void>;
  mirrorCurrent: () => Promise<void>;
  selectHistoryItem: (item: GenerateResult) => void;
  deleteHistoryItem: (jobId: string) => Promise<void>;
  clearError: () => void;
}

interface StudioMeta {
  health: HealthResponse | null;
  models: ModelOption[];
  presets: AnimationPreset[];
  selectedModel: ModelOption;
  canGenerate: boolean;
}

interface StudioContextValue {
  state: StudioState;
  actions: StudioActions;
  meta: StudioMeta;
}

const StudioContext = createContext<StudioContextValue | null>(null);

export function useStudio(): StudioContextValue {
  const ctx = use(StudioContext);
  if (!ctx) {
    throw new Error("useStudio must be used inside StudioProvider");
  }
  return ctx;
}

export function StudioProvider({ children }: { children: React.ReactNode }) {
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [models, setModels] = useState<ModelOption[]>(FALLBACK_MODELS);
  const [presets, setPresets] = useState<AnimationPreset[]>(FALLBACK_PRESETS);

  const [file, setFile] = useState<File | null>(null);
  const [previewUrl, setPreviewUrl] = useState<string | null>(null);
  const [prompt, setPromptState] = useState<string>(FALLBACK_PRESETS[0].prompt);
  const [activePresetId, setActivePresetId] = useState<string | null>(
    FALLBACK_PRESETS[0].id
  );
  const [modelId, setModelId] = useState<string>(FALLBACK_MODELS[0].id);
  const [facing, setFacing] = useState<FacingDirection>("right");
  const [bodyType, setBodyType] = useState<BodyType>("auto");
  const [fps, setFps] = useState<number>(10);
  const [frameCount, setFrameCount] = useState<FrameCountOption>(8);
  const [isGenerating, setIsGenerating] = useState<boolean>(false);
  const [isMirroring, setIsMirroring] = useState<boolean>(false);
  const [elapsedSeconds, setElapsedSeconds] = useState<number>(0);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<GenerateResult | null>(null);
  const [history, setHistory] = useState<GenerateResult[]>([]);
  const [totalCostUsd, setTotalCostUsd] = useState<number>(0);

  const timerRef = useRef<number | null>(null);

  useEffect(() => {
    let active = true;
    let retryTimer: number | null = null;

    const connect = async () => {
      const data = await fetchStudioBootstrap();
      if (!active) return;
      setHealth(data.health);
      setModels(data.models);
      setPresets(data.presets);
      if (data.history.length > 0) {
        setHistory(data.history);
      }
      setTotalCostUsd(data.totalCostUsd);
      if (data.health?.status !== "ok") {
        retryTimer = window.setTimeout(connect, 4000);
      }
    };

    connect();
    return () => {
      active = false;
      if (retryTimer !== null) {
        window.clearTimeout(retryTimer);
      }
    };
  }, []);

  useEffect(() => {
    return () => {
      if (previewUrl) URL.revokeObjectURL(previewUrl);
    };
  }, [previewUrl]);

  const selectFile = useCallback((nextFile: File | null) => {
    setError(null);
    setFile(nextFile);
    setPreviewUrl((prev) => {
      if (prev) URL.revokeObjectURL(prev);
      return nextFile ? URL.createObjectURL(nextFile) : null;
    });
  }, []);

  const setPrompt = useCallback((value: string) => {
    setPromptState(value);
    setActivePresetId(null);
  }, []);

  const applyPreset = useCallback((preset: AnimationPreset) => {
    setPromptState(preset.prompt);
    setActivePresetId(preset.id);
    if (preset.category === "non_humanoid") {
      setBodyType("non_humanoid");
    }
    setError(null);
  }, []);

  const selectedModel = useMemo(
    () => models.find((m) => m.id === modelId) ?? models[0] ?? FALLBACK_MODELS[0],
    [models, modelId]
  );

  const canGenerate = Boolean(file && prompt.trim().length > 0 && !isGenerating);

  const generate = useCallback(async () => {
    if (!file || !prompt.trim() || isGenerating) return;
    setError(null);
    setIsGenerating(true);
    setElapsedSeconds(0);

    const startedAt = Date.now();
    timerRef.current = window.setInterval(() => {
      setElapsedSeconds(Math.floor((Date.now() - startedAt) / 1000));
    }, 500);

    try {
      const label = activePresetId ?? "custom_anim";
      const data = await requestSpriteGeneration({
        file,
        prompt: prompt.trim(),
        model: selectedModel.id,
        provider: selectedModel.provider,
        facing,
        bodyType,
        fps,
        frameCount,
        label,
      });
      setResult(data);
      setHistory((prev) => [data, ...prev.filter((h) => h.job_id !== data.job_id)]);
      if (!data.cached && data.cost_usd) {
        setTotalCostUsd((prev) => Number((prev + (data.cost_usd ?? 0)).toFixed(4)));
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to generate sprite sheet.");
    } finally {
      if (timerRef.current !== null) {
        window.clearInterval(timerRef.current);
        timerRef.current = null;
      }
      setIsGenerating(false);
    }
  }, [file, prompt, isGenerating, activePresetId, selectedModel, facing, bodyType, fps, frameCount]);

  const mirrorCurrent = useCallback(async () => {
    if (!result || isMirroring || isGenerating) return;
    setError(null);
    setIsMirroring(true);
    try {
      const mirrored = await mirrorHistoryRecord(result.job_id);
      setResult(mirrored);
      setFacing(mirrored.facing);
      setHistory((prev) => [mirrored, ...prev.filter((h) => h.job_id !== mirrored.job_id)]);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to mirror sprite sheet.");
    } finally {
      setIsMirroring(false);
    }
  }, [result, isMirroring, isGenerating]);

  const selectHistoryItem = useCallback((item: GenerateResult) => {
    setError(null);
    setResult(item);
    setPromptState(item.prompt);
    setActivePresetId(null);
    setModelId(item.model);
    setFacing(item.facing);
    setBodyType(item.body_type ?? "auto");
    setFps(item.fps);
    if (item.frame_count === 8 || item.frame_count === 12 || item.frame_count === 16) {
      setFrameCount(item.frame_count);
    }

    // Load saved reference image back into the uploader so user can inspect or re-generate
    fetch(assetUrl(item.reference_url))
      .then((res) => (res.ok ? res.blob() : null))
      .then((blob) => {
        if (!blob) return;
        const restoredFile = new File([blob], item.reference_filename || "reference.png", {
          type: blob.type || "image/png",
        });
        setFile(restoredFile);
        setPreviewUrl((prev) => {
          if (prev) URL.revokeObjectURL(prev);
          return URL.createObjectURL(restoredFile);
        });
      })
      .catch(() => {
        // Keep output visible even if reference file fetch fails
      });
  }, []);

  const deleteHistoryItem = useCallback(async (jobId: string) => {
    const ok = await deleteHistoryRecord(jobId);
    if (!ok) return;
    setHistory((prev) => prev.filter((item) => item.job_id !== jobId));
    setResult((prev) => (prev?.job_id === jobId ? null : prev));
  }, []);

  const clearError = useCallback(() => setError(null), []);

  const value = useMemo<StudioContextValue>(
    () => ({
      state: {
        file,
        previewUrl,
        prompt,
        activePresetId,
        modelId,
        facing,
        bodyType,
        fps,
        frameCount,
        isGenerating,
        isMirroring,
        elapsedSeconds,
        error,
        result,
        history,
        totalCostUsd,
      },
      actions: {
        selectFile,
        setPrompt,
        applyPreset,
        setModelId,
        setFacing,
        setBodyType,
        setFps,
        setFrameCount,
        generate,
        mirrorCurrent,
        selectHistoryItem,
        deleteHistoryItem,
        clearError,
      },
      meta: {
        health,
        models,
        presets,
        selectedModel,
        canGenerate,
      },
    }),
    [
      file,
      previewUrl,
      prompt,
      activePresetId,
      modelId,
      facing,
      bodyType,
      fps,
      frameCount,
      isGenerating,
      isMirroring,
      elapsedSeconds,
      error,
      result,
      history,
      totalCostUsd,
      selectFile,
      setPrompt,
      applyPreset,
      generate,
      mirrorCurrent,
      selectHistoryItem,
      deleteHistoryItem,
      clearError,
      health,
      models,
      presets,
      selectedModel,
      canGenerate,
    ]
  );

  return <StudioContext value={value}>{children}</StudioContext>;
}
