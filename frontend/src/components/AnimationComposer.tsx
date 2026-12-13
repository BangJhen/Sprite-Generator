"use client";

import { useMemo, useState } from "react";
import {
  DuplicateConfirmModal,
  PackageConfirmModal,
} from "@/components/PackageConfirmModal";
import {
  useStudio,
  type FacingDirection,
} from "@/components/StudioProvider";
import type { BodyType, FrameCountOption, PresetCategory } from "@/lib/api";

const FACING_OPTIONS: { value: FacingDirection; label: string }[] = [
  { value: "right", label: "Right" },
  { value: "left", label: "Left" },
  { value: "front", label: "Front" },
];

const BODY_OPTIONS: { value: BodyType; label: string }[] = [
  { value: "auto", label: "Auto" },
  { value: "non_humanoid", label: "Non-humanoid" },
];

const FRAME_OPTIONS: { value: FrameCountOption; label: string; grid: string }[] = [
  { value: 8, label: "8F", grid: "4×2" },
  { value: 12, label: "12F", grid: "4×3" },
  { value: 16, label: "16F", grid: "4×4" },
];

function scalePromptToFrames(prompt: string, targetFrames: FrameCountOption): string {
  const base8 = prompt
    .replace(/\b(12|16)-frame\b/gi, "8-frame")
    .replace(/\b(12|16) frames\b/gi, "8 frames");
  if (targetFrames === 8) return base8;

  const mapNum = (n: number) => {
    if (n <= 1) return 1;
    if (n >= 8) return targetFrames;
    return Math.max(1, Math.min(targetFrames, Math.round(((n - 1) * (targetFrames - 1)) / 7) + 1));
  };

  return base8
    .replace(/\b8-frame\b/gi, `${targetFrames}-frame`)
    .replace(/\b8 frames\b/gi, `${targetFrames} frames`)
    .replace(/\bFrame\s+(\d+)(?:\s*[-–]\s*(\d+))?/gi, (full, aStr, bStr) => {
      const a = Number(aStr);
      if (a > 8) return full;
      const ma = mapNum(a);
      if (bStr) {
        const mb = mapNum(Number(bStr));
        return `Frame ${ma}-${Math.max(ma, mb)}`;
      }
      return `Frame ${ma}`;
    });
}

export function AnimationComposer() {
  const { state, actions, meta } = useStudio();
  const [category, setCategory] = useState<PresetCategory>("general");
  const [showPackModal, setShowPackModal] = useState(false);
  const [dupPromptState, setDupPromptState] = useState<{
    baseLabel: string;
    nextLabel: string;
  } | null>(null);

  const packPresets = useMemo(() => {
    const ids =
      state.bodyType === "non_humanoid"
        ? ["nh_idle", "nh_move", "nh_hop", "nh_pulse", "nh_guard", "nh_hurt"]
        : ["idle", "walk", "jump", "punch", "block", "hurt"];
    return ids
      .map((id) => meta.presets.find((p) => p.id === id))
      .filter((p): p is NonNullable<typeof p> => Boolean(p));
  }, [meta.presets, state.bodyType]);

  const handleSingleGenerate = () => {
    const base = state.activePresetId ?? "custom_anim";
    const dup = actions.resolveDuplicateLabel(base);
    if (dup.isDuplicate) {
      setDupPromptState({ baseLabel: base, nextLabel: dup.nextLabel });
      return;
    }
    void actions.generate({ labelOverride: dup.nextLabel });
  };

  const visiblePresets = useMemo(
    () => meta.presets.filter((p) => (p.category ?? "general") === category),
    [meta.presets, category]
  );

  const activePreset = useMemo(
    () => meta.presets.find((p) => p.id === state.activePresetId) ?? null,
    [meta.presets, state.activePresetId]
  );

  const generalCount = meta.presets.filter((p) => (p.category ?? "general") === "general").length;
  const nonHumanoidCount = meta.presets.filter((p) => p.category === "non_humanoid").length;
  const weaponCount = meta.presets.filter((p) => p.category === "weapon").length;
  const petCount = meta.presets.filter((p) => p.category === "pet").length;

  const handleBodyChange = (next: BodyType) => {
    actions.setBodyType(next);
    if (next === "non_humanoid") {
      setCategory("non_humanoid");
      const firstNh = meta.presets.find((p) => p.category === "non_humanoid");
      if (firstNh && activePreset?.category !== "non_humanoid") {
        actions.applyPreset(firstNh);
      }
    }
  };

  return (
    <section className="pixel-card flex flex-col gap-4 rounded-lg p-4">
      <div>
        <div className="mb-1.5 flex items-center justify-between">
          <div className="flex items-center gap-2">
            <span className="font-pixel rounded-[3px] bg-[var(--ink-primary)] px-1.5 py-0.5 text-[9px] text-white">
              02
            </span>
            <span className="text-[13px] font-semibold text-[var(--ink-primary)]">
              Character anatomy
            </span>
          </div>
          <span className="text-[11px] text-[var(--ink-secondary)]">
            {state.bodyType === "non_humanoid"
              ? "No human limbs added"
              : "Matches reference"}
          </span>
        </div>
        <div className="grid grid-cols-2 rounded-md border border-[var(--border-hairline)] bg-[var(--bg-subtle)] p-0.5">
          {BODY_OPTIONS.map((opt) => {
            const active = state.bodyType === opt.value;
            return (
              <button
                key={opt.value}
                type="button"
                onClick={() => handleBodyChange(opt.value)}
                className={`rounded-[4px] py-1.5 text-[12px] font-medium transition-colors ${
                  active
                    ? "border border-[var(--border-ink)] bg-white text-[var(--ink-primary)] shadow-[1px_1px_0px_#18181b]"
                    : "border border-transparent text-[var(--ink-secondary)] hover:text-[var(--ink-primary)]"
                }`}
              >
                {opt.label}
              </button>
            );
          })}
        </div>
        {state.bodyType === "non_humanoid" ? (
          <p className="mt-1.5 text-[11.5px] text-[var(--ink-secondary)]">
            Locks silhouette for bots, slimes, pets, or floating characters — prevents AI from inventing legs, hands, neck, or hair.
          </p>
        ) : null}
      </div>

      <div>
        <div className="mb-2 flex items-center justify-between">
          <label
            htmlFor="animation-prompt"
            className="text-[13.5px] font-semibold text-[var(--ink-primary)]"
          >
            Animation prompt
          </label>
          <span className="font-pixel rounded-[3px] border border-[var(--border-hairline)] bg-[var(--bg-canvas)] px-1.5 py-0.5 text-[9px] text-[var(--ink-secondary)]">
            {FRAME_OPTIONS.find((f) => f.value === state.frameCount)?.grid ?? "4×2"} GRID · {state.frameCount}F
          </span>
        </div>

        <div className="mb-2.5 inline-flex flex-wrap rounded-md border border-[var(--border-hairline)] bg-[var(--bg-subtle)] p-0.5 text-[12px]">
          <button
            type="button"
            onClick={() => setCategory("general")}
            className={`rounded-[4px] px-2.5 py-1 font-medium transition-colors ${
              category === "general"
                ? "border border-[var(--border-ink)] bg-white text-[var(--ink-primary)] shadow-[1px_1px_0px_#18181b]"
                : "border border-transparent text-[var(--ink-secondary)] hover:text-[var(--ink-primary)]"
            }`}
          >
            General ({generalCount})
          </button>
          <button
            type="button"
            onClick={() => setCategory("non_humanoid")}
            className={`rounded-[4px] px-2.5 py-1 font-medium transition-colors ${
              category === "non_humanoid"
                ? "border border-[var(--border-ink)] bg-white text-[var(--ink-primary)] shadow-[1px_1px_0px_#18181b]"
                : "border border-transparent text-[var(--ink-secondary)] hover:text-[var(--ink-primary)]"
            }`}
          >
            Non-humanoid ({nonHumanoidCount})
          </button>
          <button
            type="button"
            onClick={() => setCategory("weapon")}
            className={`rounded-[4px] px-2.5 py-1 font-medium transition-colors ${
              category === "weapon"
                ? "border border-[var(--border-ink)] bg-white text-[var(--ink-primary)] shadow-[1px_1px_0px_#18181b]"
                : "border border-transparent text-[var(--ink-secondary)] hover:text-[var(--ink-primary)]"
            }`}
          >
            Weapon ({weaponCount})
          </button>
          <button
            type="button"
            onClick={() => setCategory("pet")}
            className={`rounded-[4px] px-2.5 py-1 font-medium transition-colors ${
              category === "pet"
                ? "border border-[var(--border-ink)] bg-white text-[var(--ink-primary)] shadow-[1px_1px_0px_#18181b]"
                : "border border-transparent text-[var(--ink-secondary)] hover:text-[var(--ink-primary)]"
            }`}
          >
            Pet ({petCount})
          </button>
        </div>

        <div className="mb-2.5 flex flex-wrap gap-1.5">
          {visiblePresets.map((preset) => {
            const isSelected = state.activePresetId === preset.id;
            return (
              <button
                key={preset.id}
                type="button"
                onClick={() => {
                  actions.applyPreset(
                    state.frameCount === 8
                      ? preset
                      : { ...preset, prompt: scalePromptToFrames(preset.prompt, state.frameCount) }
                  );
                }}
                className={`rounded-[4px] border px-2.5 py-1 text-[12px] font-medium transition-colors ${
                  isSelected
                    ? "border-[var(--border-ink)] bg-[var(--ink-primary)] text-white shadow-[1px_1px_0px_#2563eb]"
                    : "border-[var(--border-hairline)] bg-[var(--bg-canvas)] text-[var(--ink-secondary)] hover:border-[var(--border-ink)] hover:text-[var(--ink-primary)]"
                }`}
              >
                {preset.label}
              </button>
            );
          })}
        </div>

        {activePreset?.requires ? (
          <p className="mb-2 rounded-md border border-[#fde68a] bg-[#fffbeb] px-2.5 py-1.5 text-[11.5px] text-[#92400e]">
            Requires asset: {activePreset.requires}.
          </p>
        ) : null}

        <textarea
          id="animation-prompt"
          rows={4}
          value={state.prompt}
          onChange={(e) => actions.setPrompt(e.target.value)}
          placeholder="Describe each phase of the 8-frame animation..."
          className="w-full resize-none rounded-lg border border-[var(--border-hairline)] bg-[var(--bg-canvas)] px-3 py-2.5 text-[13px] leading-relaxed text-[var(--ink-primary)] outline-none transition-colors focus:border-[var(--accent-primary)] focus:bg-white"
        />
      </div>

      <div>
        <label
          htmlFor="model-select"
          className="mb-1.5 block text-[13px] font-medium text-[var(--ink-primary)]"
        >
          Model
        </label>
        <select
          id="model-select"
          value={state.modelId}
          onChange={(e) => actions.setModelId(e.target.value)}
          className="w-full rounded-lg border border-[var(--border-hairline)] bg-[var(--bg-canvas)] px-3 py-2 text-[13px] text-[var(--ink-primary)] outline-none focus:border-[var(--accent-primary)] focus:bg-white"
        >
          {meta.models.map((m) => (
            <option key={m.id} value={m.id}>
              {m.label} (${m.cost_usd.toFixed(3)})
              {m.recommended ? " — Recommended" : ""}
            </option>
          ))}
        </select>
        <p className="mt-1 text-[12px] text-[var(--ink-secondary)]">
          {meta.selectedModel.note}
        </p>
      </div>

      <div>
        <div className="mb-1.5 flex items-center justify-between">
          <span className="text-[13px] font-medium text-[var(--ink-primary)]">
            Frames (smoothness)
          </span>
          <span className="text-[11px] text-[var(--ink-secondary)]">
            Same API cost · 1 call
          </span>
        </div>
        <div className="grid grid-cols-3 rounded-md border border-[var(--border-hairline)] bg-[var(--bg-subtle)] p-0.5">
          {FRAME_OPTIONS.map((opt) => {
            const active = state.frameCount === opt.value;
            return (
              <button
                key={opt.value}
                type="button"
                onClick={() => {
                  actions.setFrameCount(opt.value);
                  const activePreset = meta.presets.find((p) => p.id === state.activePresetId);
                  if (activePreset) {
                    actions.applyPreset({
                      ...activePreset,
                      prompt: scalePromptToFrames(activePreset.prompt, opt.value),
                    });
                  } else if (state.prompt.trim()) {
                    actions.setPrompt(scalePromptToFrames(state.prompt, opt.value));
                  }
                }}
                className={`rounded-[4px] py-1.5 font-mono text-[12px] font-medium transition-colors ${
                  active
                    ? "border border-[var(--border-ink)] bg-white text-[var(--ink-primary)] shadow-[1px_1px_0px_#18181b]"
                    : "border border-transparent text-[var(--ink-secondary)] hover:text-[var(--ink-primary)]"
                }`}
              >
                {opt.label} ({opt.grid})
              </button>
            );
          })}
        </div>
      </div>

      <div className="grid grid-cols-2 gap-3">
        <div>
          <span className="mb-1.5 block text-[13px] font-medium text-[var(--ink-primary)]">
            Facing
          </span>
          <div className="grid grid-cols-3 rounded-lg bg-[var(--bg-subtle)] p-1">
            {FACING_OPTIONS.map((opt) => {
              const active = state.facing === opt.value;
              return (
                <button
                  key={opt.value}
                  type="button"
                  onClick={() => actions.setFacing(opt.value)}
                  className={`rounded-md py-1.5 text-[12px] font-medium transition-colors ${
                    active
                      ? "bg-white text-[var(--ink-primary)] shadow-xs"
                      : "text-[var(--ink-secondary)] hover:text-[var(--ink-primary)]"
                  }`}
                >
                  {opt.label}
                </button>
              );
            })}
          </div>
        </div>

        <div>
          <div className="mb-1.5 flex items-center justify-between">
            <label
              htmlFor="fps-range"
              className="text-[13px] font-medium text-[var(--ink-primary)]"
            >
              Playback
            </label>
            <span className="font-mono text-[12px] text-[var(--ink-secondary)]">
              {state.fps} fps
            </span>
          </div>
          <div className="flex h-[34px] items-center rounded-lg border border-[var(--border-hairline)] bg-[var(--bg-canvas)] px-3">
            <input
              id="fps-range"
              type="range"
              min={6}
              max={16}
              step={1}
              value={state.fps}
              onChange={(e) => actions.setFps(Number(e.target.value))}
              className="w-full accent-[var(--accent-primary)]"
            />
          </div>
        </div>
      </div>

      {state.error ? (
        <div
          role="alert"
          className="rounded-lg border border-[#fecaca] bg-[#fef2f2] px-3 py-2.5 text-[12px] text-[var(--status-err)]"
        >
          {state.error}
        </div>
      ) : null}

      <button
        type="button"
        disabled={!meta.canGenerate}
        onClick={handleSingleGenerate}
        className="pixel-btn-primary font-pixel flex h-11 w-full items-center justify-center rounded-md bg-[var(--accent-primary)] px-4 text-[12px] font-bold tracking-wide text-white disabled:cursor-not-allowed disabled:bg-[#93c5fd] disabled:text-white"
      >
        {state.batchProgress
          ? `PACK ${state.batchProgress.current}/${state.batchProgress.total}: ${state.batchProgress.label.toUpperCase()} (${state.elapsedSeconds}S)`
          : state.isGenerating
            ? `GENERATING ${state.frameCount}F (${state.elapsedSeconds}S)...`
            : "GENERATE SPRITE SHEET"}
      </button>

      <button
        type="button"
        disabled={!meta.canGenerate || packPresets.length === 0}
        onClick={() => setShowPackModal(true)}
        className="flex h-10 w-full items-center justify-between rounded-md border-[1.5px] border-[#18181b] bg-white px-3.5 text-[12px] font-semibold text-[#18181b] shadow-[2px_2px_0px_#d6d3c7] transition-colors hover:bg-[#eceae2] disabled:cursor-not-allowed disabled:opacity-50"
      >
        <span>Generate Starter Pack ({packPresets.length} anims)</span>
        <span className="font-mono text-[11px] text-[var(--ink-secondary)]">
          ~${(packPresets.length * meta.selectedModel.cost_usd).toFixed(3)}
        </span>
      </button>

      <PackageConfirmModal
        key={`${state.bodyType}-${packPresets.length}-${showPackModal}`}
        open={showPackModal}
        onClose={() => setShowPackModal(false)}
        packPresets={packPresets}
      />

      <DuplicateConfirmModal
        open={Boolean(dupPromptState)}
        baseLabel={dupPromptState?.baseLabel ?? ""}
        nextLabel={dupPromptState?.nextLabel ?? ""}
        costUsd={meta.selectedModel.cost_usd}
        onCancel={() => setDupPromptState(null)}
        onConfirm={() => {
          const next = dupPromptState?.nextLabel;
          setDupPromptState(null);
          void actions.generate({ labelOverride: next, forceRegenerate: true });
        }}
      />
    </section>
  );
}
