"use client";

import { useRef, useState } from "react";
import { useStudio } from "@/components/StudioProvider";

export function CharacterUploader() {
  const { state, actions } = useStudio();
  const inputRef = useRef<HTMLInputElement | null>(null);
  const [isDragging, setIsDragging] = useState(false);

  const handleFiles = (files: FileList | null) => {
    const picked = files?.[0];
    if (!picked) return;
    if (!picked.type.startsWith("image/")) return;
    actions.selectFile(picked);
  };

  return (
    <section className="rounded-xl border border-[var(--border-hairline)] bg-[var(--bg-surface)] p-4">
      <div className="mb-3 flex items-center justify-between">
        <h2 className="text-[14px] font-semibold text-[var(--ink-primary)]">
          Character reference
        </h2>
        {state.file ? (
          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={() => inputRef.current?.click()}
              className="text-[12px] font-medium text-[var(--accent-primary)] hover:underline"
            >
              Replace
            </button>
            <button
              type="button"
              onClick={() => actions.selectFile(null)}
              className="text-[12px] font-medium text-[var(--ink-secondary)] hover:text-[var(--ink-primary)]"
            >
              Clear
            </button>
          </div>
        ) : null}
      </div>

      <input
        ref={inputRef}
        type="file"
        accept="image/png,image/jpeg,image/webp"
        onChange={(e) => handleFiles(e.target.files)}
        className="sr-only"
        aria-label="Upload character reference image"
      />

      {state.previewUrl ? (
        <div className="flex items-center gap-3.5 rounded-lg border border-[var(--border-hairline)] bg-[var(--bg-canvas)] p-3">
          <div className="pixel-checkerboard flex h-24 w-24 shrink-0 items-center justify-center overflow-hidden rounded-md border border-[var(--border-hairline)]">
            <img
              src={state.previewUrl}
              alt="Character reference preview"
              className="pixelated max-h-20 max-w-20 object-contain"
            />
          </div>
          <div className="min-w-0 flex-1">
            <p className="truncate text-[13px] font-medium text-[var(--ink-primary)]">
              {state.file?.name}
            </p>
            <p className="mt-1 font-mono text-[12px] text-[var(--ink-secondary)]">
              {state.file ? `${Math.round(state.file.size / 1024)} KB` : ""}
            </p>
            <p className="mt-1.5 text-[12px] text-[var(--ink-secondary)]">
              Solid white or transparent background works best.
            </p>
          </div>
        </div>
      ) : (
        <button
          type="button"
          onClick={() => inputRef.current?.click()}
          onDragOver={(e) => {
            e.preventDefault();
            setIsDragging(true);
          }}
          onDragLeave={() => setIsDragging(false)}
          onDrop={(e) => {
            e.preventDefault();
            setIsDragging(false);
            handleFiles(e.dataTransfer.files);
          }}
          className={`flex w-full flex-col items-center justify-center rounded-lg border border-dashed px-4 py-8 text-center transition-colors ${
            isDragging
              ? "border-[var(--accent-primary)] bg-[#eff6ff]"
              : "border-[#cbd5e1] bg-[var(--bg-canvas)] hover:border-[#94a3b8]"
          }`}
        >
          <span className="text-[13px] font-medium text-[var(--ink-primary)]">
            Drop character PNG here, or browse files
          </span>
          <span className="mt-1 text-[12px] text-[var(--ink-secondary)]">
            PNG, JPG, or WebP — full-body pixel art or 2D character
          </span>
        </button>
      )}
    </section>
  );
}
