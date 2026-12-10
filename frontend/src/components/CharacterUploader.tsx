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
    <section className="pixel-card rounded-lg p-4">
      <div className="mb-3 flex items-center justify-between">
        <div className="flex items-center gap-2">
          <span className="font-pixel rounded-[3px] bg-[var(--ink-primary)] px-1.5 py-0.5 text-[9px] text-white">
            01
          </span>
          <h2 className="text-[14px] font-semibold text-[var(--ink-primary)]">
            Character reference
          </h2>
        </div>
        {state.file ? (
          <div className="flex items-center gap-2.5">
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
        <div className="flex items-center gap-3.5 rounded-md border-[1.5px] border-[var(--border-hairline)] bg-[var(--bg-canvas)] p-3">
          <div className="pixel-checkerboard flex h-24 w-24 shrink-0 items-center justify-center overflow-hidden rounded border-[1.5px] border-[var(--border-ink)]">
            <img
              src={state.previewUrl}
              alt="Character reference preview"
              className="pixelated max-h-20 max-w-20 object-contain"
            />
          </div>
          <div className="min-w-0 flex-1">
            <p className="truncate text-[13px] font-semibold text-[var(--ink-primary)]">
              {state.file?.name}
            </p>
            <p className="mt-1 font-mono text-[11.5px] text-[var(--ink-secondary)]">
              {state.file ? `${Math.round(state.file.size / 1024)} KB` : ""}
            </p>
            <p className="mt-1.5 text-[11.5px] text-[var(--ink-secondary)]">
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
          className={`flex w-full flex-col items-center justify-center rounded-md border-[1.5px] border-dashed px-4 py-7 text-center transition-colors ${
            isDragging
              ? "border-[var(--accent-primary)] bg-[#eff6ff]"
              : "border-[#a8a29e] bg-[var(--bg-canvas)] hover:border-[var(--border-ink)] hover:bg-white"
          }`}
        >
          <div className="mb-2.5 flex h-9 w-9 items-center justify-center rounded border-[1.5px] border-[var(--border-ink)] bg-white shadow-[2px_2px_0px_#d6d3c7]">
            <svg
              width="16"
              height="16"
              viewBox="0 0 8 8"
              shapeRendering="crispEdges"
              fill="none"
            >
              <rect x="3" y="1" width="2" height="1" fill="#18181b" />
              <rect x="2" y="2" width="4" height="1" fill="#18181b" />
              <rect x="3" y="3" width="2" height="3" fill="#2563eb" />
              <rect x="1" y="6" width="6" height="1" fill="#18181b" />
            </svg>
          </div>
          <span className="text-[13px] font-semibold text-[var(--ink-primary)]">
            Drop character PNG here, or browse
          </span>
          <span className="mt-1 text-[12px] text-[var(--ink-secondary)]">
            PNG, JPG, or WebP — pixel art or 2D sprite
          </span>
        </button>
      )}
    </section>
  );
}
