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
  createCharacterRecord,
  deleteCharacterRecord,
  deleteHistoryRecord,
  FALLBACK_MODELS,
  FALLBACK_PRESETS,
  fetchStudioBootstrap,
  flipHistoryInPlace,
  mirrorHistoryRecord,
  requestSpriteGeneration,
  updateHistoryFps,
  type AnimationPreset,
  type BodyType,
  type CharacterRecord,
  type FrameCountOption,
  type GenerateResult,
  type HealthResponse,
  type ModelOption,
} from "@/lib/api";

export type FacingDirection = "right" | "left" | "front";
export type StudioViewMode = "studio" | "sandbox";

interface StudioState {
  viewMode: StudioViewMode;
  file: File | null;
  previewUrl: string | null;
  selectedCharacter: CharacterRecord | null;
  characters: CharacterRecord[];
  isSavingCharacter: boolean;
  prompt: string;
  activePresetId: string | null;
  modelId: string;
  facing: FacingDirection;
  bodyType: BodyType;
  fps: number;
  frameCount: FrameCountOption;
  isGenerating: boolean;
  batchProgress: { current: number; total: number; label: string } | null;
  isMirroring: boolean;
  assetRevision: number;
  elapsedSeconds: number;
  error: string | null;
  result: GenerateResult | null;
  history: GenerateResult[];
  totalCostUsd: number;
}

interface StudioActions {
  setViewMode: (mode: StudioViewMode) => void;
  selectFile: (file: File | null) => void;
  selectCharacter: (character: CharacterRecord | null) => void;
  saveCurrentAsCharacter: (name: string) => Promise<void>;
  deleteCharacter: (characterId: string) => Promise<void>;
  setPrompt: (value: string) => void;
  applyPreset: (preset: AnimationPreset) => void;
  setModelId: (id: string) => void;
  setFacing: (dir: FacingDirection) => void;
  setBodyType: (bodyType: BodyType) => void;
  setFps: (fps: number) => void;
  setFrameCount: (count: FrameCountOption) => void;
  generate: (options?: { labelOverride?: string; forceRegenerate?: boolean }) => Promise<void>;
  generateBatch: (
    presets: AnimationPreset[],
    options: { skipDuplicates: boolean }
  ) => Promise<void>;
  resolveDuplicateLabel: (baseLabel: string) => {
    isDuplicate: boolean;
    nextLabel: string;
  };
  mirrorCurrent: () => Promise<void>;
  flipCurrentInPlace: () => Promise<void>;
  retimeCurrentFps: (nextFps: number) => Promise<void>;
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

  const [viewMode, setViewMode] = useState<StudioViewMode>("studio");
  const [file, setFile] = useState<File | null>(null);
  const [previewUrl, setPreviewUrl] = useState<string | null>(null);
  const [selectedCharacter, setSelectedCharacter] = useState<CharacterRecord | null>(null);
  const [characters, setCharacters] = useState<CharacterRecord[]>([]);
  const [isSavingCharacter, setIsSavingCharacter] = useState<boolean>(false);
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
  const [batchProgress, setBatchProgress] = useState<{
    current: number;
    total: number;
    label: string;
  } | null>(null);
  const [isMirroring, setIsMirroring] = useState<boolean>(false);
  const [assetRevision, setAssetRevision] = useState<number>(0);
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
      setCharacters(data.characters);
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
    setSelectedCharacter(null);
    setFile(nextFile);
    setPreviewUrl((prev) => {
      if (prev && prev.startsWith("blob:")) URL.revokeObjectURL(prev);
      return nextFile ? URL.createObjectURL(nextFile) : null;
    });
  }, []);

  const selectCharacter = useCallback((character: CharacterRecord | null) => {
    setError(null);
    setSelectedCharacter(character);
    setFile(null);
    setPreviewUrl((prev) => {
      if (prev && prev.startsWith("blob:")) URL.revokeObjectURL(prev);
      return character ? assetUrl(character.image_url) : null;
    });
    if (character) {
      setBodyType(character.body_type);
    }
  }, []);

  const saveCurrentAsCharacter = useCallback(
    async (name: string) => {
      if (!file || !name.trim() || isSavingCharacter) return;
      setError(null);
      setIsSavingCharacter(true);
      try {
        const saved = await createCharacterRecord({
          name: name.trim(),
          bodyType,
          file,
        });
        setCharacters((prev) => [saved, ...prev]);
        setSelectedCharacter(saved);
        setFile(null);
        setPreviewUrl((prev) => {
          if (prev && prev.startsWith("blob:")) URL.revokeObjectURL(prev);
          return assetUrl(saved.image_url);
        });
      } catch (err) {
        setError(err instanceof Error ? err.message : "Failed to save character.");
      } finally {
        setIsSavingCharacter(false);
      }
    },
    [file, bodyType, isSavingCharacter]
  );

  const deleteCharacter = useCallback(async (characterId: string) => {
    const ok = await deleteCharacterRecord(characterId);
    if (!ok) return;
    setCharacters((prev) => prev.filter((c) => c.character_id !== characterId));
    setSelectedCharacter((prev) => {
      if (prev?.character_id === characterId) {
        setPreviewUrl(null);
        return null;
      }
      return prev;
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

  const canGenerate = Boolean(
    (file || selectedCharacter) && prompt.trim().length > 0 && !isGenerating
  );

  const resolveDuplicateLabel = useCallback(
    (baseLabel: string) => {
      const cleanBase = baseLabel.trim().toLowerCase() || "custom_anim";
      const scopedHistory = history.filter((item) => {
        if (selectedCharacter) {
          return item.character_id === selectedCharacter.character_id;
        }
        if (file) {
          return item.reference_filename === file.name && !item.character_id;
        }
        return false;
      });
      const existingLabels = new Set(scopedHistory.map((item) => item.label.toLowerCase()));
      if (!existingLabels.has(cleanBase)) {
        return { isDuplicate: false, nextLabel: cleanBase };
      }
      let idx = 2;
      while (existingLabels.has(`${cleanBase} (${idx})`)) {
        idx += 1;
      }
      return { isDuplicate: true, nextLabel: `${cleanBase} (${idx})` };
    },
    [history, selectedCharacter, file]
  );

  const generate = useCallback(
    async (options?: { labelOverride?: string; forceRegenerate?: boolean }) => {
      if ((!file && !selectedCharacter) || !prompt.trim() || isGenerating) return;
      setError(null);
      setIsGenerating(true);
      setElapsedSeconds(0);

      const startedAt = Date.now();
      timerRef.current = window.setInterval(() => {
        setElapsedSeconds(Math.floor((Date.now() - startedAt) / 1000));
      }, 500);

      try {
        const label = options?.labelOverride ?? activePresetId ?? "custom_anim";
        const data = await requestSpriteGeneration({
          file: selectedCharacter ? null : file,
          characterId: selectedCharacter?.character_id ?? null,
          prompt: prompt.trim(),
          model: selectedModel.id,
          provider: selectedModel.provider,
          facing,
          bodyType,
          fps,
          frameCount,
          label,
          forceRegenerate: options?.forceRegenerate ?? false,
        });
        setResult(data);
        setHistory((prev) => [data, ...prev.filter((h) => h.job_id !== data.job_id)]);
        if (data.character_id && !data.cached) {
          setCharacters((prev) =>
            prev.map((c) =>
              c.character_id === data.character_id
                ? { ...c, animation_count: c.animation_count + 1 }
                : c
            )
          );
        }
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
    },
    [
      file,
      selectedCharacter,
      prompt,
      isGenerating,
      activePresetId,
      selectedModel,
      facing,
      bodyType,
      fps,
      frameCount,
    ]
  );

  const generateBatch = useCallback(
    async (
      targetPresets: AnimationPreset[],
      options: { skipDuplicates: boolean }
    ) => {
      if ((!file && !selectedCharacter) || isGenerating || targetPresets.length === 0) return;

      const existingLabels = new Set(
        history
          .filter((item) => {
            if (selectedCharacter) return item.character_id === selectedCharacter.character_id;
            if (file) return item.reference_filename === file.name && !item.character_id;
            return false;
          })
          .map((item) => item.label.toLowerCase())
      );

      const queue: { preset: AnimationPreset; label: string; forceRegenerate: boolean }[] = [];
      for (const preset of targetPresets) {
        const base = preset.id.toLowerCase();
        if (!existingLabels.has(base)) {
          queue.push({ preset, label: base, forceRegenerate: false });
          existingLabels.add(base);
        } else if (!options.skipDuplicates) {
          let idx = 2;
          while (existingLabels.has(`${base} (${idx})`)) {
            idx += 1;
          }
          const next = `${base} (${idx})`;
          queue.push({ preset, label: next, forceRegenerate: true });
          existingLabels.add(next);
        }
      }

      if (queue.length === 0) return;

      setError(null);
      setIsGenerating(true);
      setElapsedSeconds(0);
      const startedAt = Date.now();
      timerRef.current = window.setInterval(() => {
        setElapsedSeconds(Math.floor((Date.now() - startedAt) / 1000));
      }, 500);

      try {
        for (let i = 0; i < queue.length; i++) {
          const item = queue[i];
          setBatchProgress({
            current: i + 1,
            total: queue.length,
            label: item.label,
          });
          const data = await requestSpriteGeneration({
            file: selectedCharacter ? null : file,
            characterId: selectedCharacter?.character_id ?? null,
            prompt: item.preset.prompt,
            model: selectedModel.id,
            provider: selectedModel.provider,
            facing,
            bodyType,
            fps,
            frameCount,
            label: item.label,
            forceRegenerate: item.forceRegenerate,
          });
          setResult(data);
          setHistory((prev) => [data, ...prev.filter((h) => h.job_id !== data.job_id)]);
          if (data.character_id && !data.cached) {
            setCharacters((prev) =>
              prev.map((c) =>
                c.character_id === data.character_id
                  ? { ...c, animation_count: c.animation_count + 1 }
                  : c
              )
            );
          }
          if (!data.cached && data.cost_usd) {
            setTotalCostUsd((prev) => Number((prev + (data.cost_usd ?? 0)).toFixed(4)));
          }
        }
      } catch (err) {
        setError(err instanceof Error ? err.message : "Batch generation failed.");
      } finally {
        if (timerRef.current !== null) {
          window.clearInterval(timerRef.current);
          timerRef.current = null;
        }
        setBatchProgress(null);
        setIsGenerating(false);
      }
    },
    [
      file,
      selectedCharacter,
      isGenerating,
      history,
      selectedModel,
      facing,
      bodyType,
      fps,
      frameCount,
    ]
  );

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

  const flipCurrentInPlace = useCallback(async () => {
    if (!result || isMirroring || isGenerating) return;
    setError(null);
    setIsMirroring(true);
    try {
      const flipped = await flipHistoryInPlace(result.job_id);
      const bust = Date.now();
      const bustUrl = (u: string) => `${u.split("?")[0]}?v=${bust}`;
      const refreshed: GenerateResult = {
        ...flipped,
        preview_gif_url: bustUrl(flipped.preview_gif_url),
        contact_sheet_url: bustUrl(flipped.contact_sheet_url),
        spritesheet_url: bustUrl(flipped.spritesheet_url),
        raw_sheet_url: bustUrl(flipped.raw_sheet_url),
        frame_urls: flipped.frame_urls.map(bustUrl),
      };
      setResult(refreshed);
      setHistory((prev) =>
        prev.map((h) => (h.job_id === refreshed.job_id ? refreshed : h))
      );
      setAssetRevision(bust);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to flip sprite sheet.");
    } finally {
      setIsMirroring(false);
    }
  }, [result, isMirroring, isGenerating]);

  const retimeCurrentFps = useCallback(
    async (nextFps: number) => {
      if (!result) return;
      // Update UI immediately for instant live preview, then persist GIF/JSON/DB ($0.00)
      setFps(nextFps);
      setResult((prev) => (prev ? { ...prev, fps: nextFps } : prev));
      setHistory((prev) =>
        prev.map((h) => (h.job_id === result.job_id ? { ...h, fps: nextFps } : h))
      );
      try {
        const updated = await updateHistoryFps(result.job_id, nextFps);
        setResult(updated);
        setHistory((prev) =>
          prev.map((h) => (h.job_id === updated.job_id ? updated : h))
        );
      } catch (err) {
        setError(err instanceof Error ? err.message : "Failed to update playback FPS.");
      }
    },
    [result]
  );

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
        viewMode,
        file,
        previewUrl,
        selectedCharacter,
        characters,
        isSavingCharacter,
        prompt,
        activePresetId,
        modelId,
        facing,
        bodyType,
        fps,
        frameCount,
        isGenerating,
        batchProgress,
        isMirroring,
        assetRevision,
        elapsedSeconds,
        error,
        result,
        history,
        totalCostUsd,
      },
      actions: {
        setViewMode,
        selectFile,
        selectCharacter,
        saveCurrentAsCharacter,
        deleteCharacter,
        setPrompt,
        applyPreset,
        setModelId,
        setFacing,
        setBodyType,
        setFps,
        setFrameCount,
        generate,
        generateBatch,
        resolveDuplicateLabel,
        mirrorCurrent,
        flipCurrentInPlace,
        retimeCurrentFps,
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
      viewMode,
      file,
      previewUrl,
      selectedCharacter,
      characters,
      isSavingCharacter,
      prompt,
      activePresetId,
      modelId,
      facing,
      bodyType,
      fps,
      frameCount,
      isGenerating,
      batchProgress,
      isMirroring,
      assetRevision,
      elapsedSeconds,
      error,
      result,
      history,
      totalCostUsd,
      selectFile,
      selectCharacter,
      saveCurrentAsCharacter,
      deleteCharacter,
      setPrompt,
      applyPreset,
      generate,
      generateBatch,
      resolveDuplicateLabel,
      mirrorCurrent,
      flipCurrentInPlace,
      retimeCurrentFps,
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
