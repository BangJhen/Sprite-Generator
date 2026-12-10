"use client";

import { useRef, useState } from "react";
import { useStudio } from "@/components/StudioProvider";
import { assetUrl } from "@/lib/api";

export function CharacterUploader() {
  const { state, actions } = useStudio();
  const inputRef = useRef<HTMLInputElement | null>(null);
  const [isDragging, setIsDragging] = useState(false);
  const [charName, setCharName] = useState("");

  const handleFiles = (files: FileList | null) => {
    const picked = files?.[0];
    if (!picked) return;
    if (!picked.type.startsWith("image/")) return;
    actions.selectFile(picked);
    const stem = picked.name.replace(/\.[^.]+$/, "").replace(/[_-]+/g, " ");
    setCharName(stem.slice(0, 24));
  };

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!charName.trim()) return;
    await actions.saveCurrentAsCharacter(charName);
    setCharName("");
  };

  const hasSelection = Boolean(state.file || state.selectedCharacter);

  return (
    <section className="pixel-card rounded-lg p-4">
      <div className="mb-3 flex items-center justify-between">
        <div className="flex items-center gap-2">
          <span className="font-pixel rounded-[3px] bg-[var(--ink-primary)] px-1.5 py-0.5 text-[9px] text-white">
            01
          </span>
          <h2 className="text-[14px] font-semibold text-[var(--ink-primary)]">
            Character library &amp; reference
          </h2>
        </div>
        {hasSelection ? (
          <div className="flex items-center gap-2.5">
            <button
              type="button"
              onClick={() => inputRef.current?.click()}
              className="text-[12px] font-medium text-[var(--accent-primary)] hover:underline"
            >
              Upload new
            </button>
            <button
              type="button"
              onClick={() => {
                actions.selectFile(null);
                actions.selectCharacter(null);
              }}
              className="text-[12px] font-medium text-[var(--ink-secondary)] hover:text-[var(--ink-primary)]"
            >
              Clear
            </button>
          </div>
        ) : null}
      </div>

      {state.characters.length > 0 ? (
        <div className="mb-3">
          <div className="mb-1.5 flex items-center justify-between">
            <span className="text-[11.5px] font-medium text-[var(--ink-secondary)]">
              Saved characters ({state.characters.length})
            </span>
            <span className="text-[11px] text-[var(--ink-secondary)]">
              Click to reuse
            </span>
          </div>
          <div className="flex gap-1.5 overflow-x-auto pb-1">
            {state.characters.map((char) => {
              const active = state.selectedCharacter?.character_id === char.character_id;
              return (
                <div
                  key={char.character_id}
                  onClick={() => actions.selectCharacter(char)}
                  role="button"
                  tabIndex={0}
                  onKeyDown={(e) => {
                    if (e.key === "Enter" || e.key === " ") {
                      e.preventDefault();
                      actions.selectCharacter(char);
                    }
                  }}
                  className={`group relative flex shrink-0 cursor-pointer items-center gap-2 rounded-md border-[1.5px] px-2 py-1.5 transition-all ${
                    active
                      ? "border-[var(--accent-primary)] bg-[#eff6ff] shadow-[2px_2px_0px_#2563eb]"
                      : "border-[var(--border-hairline)] bg-[var(--bg-canvas)] hover:border-[var(--border-ink)] hover:bg-white"
                  }`}
                >
                  <div className="pixel-checkerboard flex h-8 w-8 items-center justify-center overflow-hidden rounded border border-[var(--border-hairline)]">
                    <img
                      src={assetUrl(char.image_url)}
                      alt={char.name}
                      className="pixelated max-h-7 max-w-7 object-contain"
                    />
                  </div>
                  <div className="pr-3">
                    <p className="max-w-[84px] truncate text-[12px] font-semibold text-[var(--ink-primary)]">
                      {char.name}
                    </p>
                    <p className="font-mono text-[10px] text-[var(--ink-secondary)]">
                      {char.animation_count} anim
                    </p>
                  </div>
                  <button
                    type="button"
                    aria-label={`Delete character ${char.name}`}
                    onClick={(e) => {
                      e.stopPropagation();
                      void actions.deleteCharacter(char.character_id);
                    }}
                    className="absolute right-1 top-1 flex h-4 w-4 items-center justify-center rounded text-[11px] text-[var(--ink-secondary)] opacity-0 hover:bg-red-50 hover:text-[var(--status-err)] group-hover:opacity-100"
                  >
                    ×
                  </button>
                </div>
              );
            })}
          </div>
        </div>
      ) : null}

      <input
        ref={inputRef}
        type="file"
        accept="image/png,image/jpeg,image/webp"
        onChange={(e) => handleFiles(e.target.files)}
        className="sr-only"
        aria-label="Upload character reference image"
      />

      {state.previewUrl ? (
        <div className="rounded-md border-[1.5px] border-[var(--border-hairline)] bg-[var(--bg-canvas)] p-3">
          <div className="flex items-center gap-3.5">
            <div className="pixel-checkerboard flex h-20 w-20 shrink-0 items-center justify-center overflow-hidden rounded border-[1.5px] border-[var(--border-ink)]">
              <img
                src={state.previewUrl}
                alt="Character reference preview"
                className="pixelated max-h-16 max-w-16 object-contain"
              />
            </div>
            <div className="min-w-0 flex-1">
              <p className="truncate text-[13px] font-semibold text-[var(--ink-primary)]">
                {state.selectedCharacter
                  ? state.selectedCharacter.name
                  : state.file?.name}
              </p>
              <p className="mt-0.5 font-mono text-[11px] text-[var(--ink-secondary)]">
                {state.selectedCharacter
                  ? `Saved · ${state.selectedCharacter.body_type === "non_humanoid" ? "Non-humanoid" : "Auto"} · ${state.selectedCharacter.animation_count} anims`
                  : state.file
                    ? `${Math.round(state.file.size / 1024)} KB · unsaved`
                    : ""}
              </p>
              <p className="mt-1 text-[11.5px] text-[var(--ink-secondary)]">
                {state.selectedCharacter
                  ? "Animations generated now auto-group into this character's package."
                  : "Save this character to reuse anytime & export animation packages."}
              </p>
            </div>
          </div>

          {state.file && !state.selectedCharacter ? (
            <form onSubmit={handleSave} className="mt-2.5 flex items-center gap-2 border-t border-[var(--border-hairline)] pt-2.5">
              <input
                type="text"
                value={charName}
                onChange={(e) => setCharName(e.target.value)}
                placeholder="Character name (e.g. HoverBot)"
                className="min-w-0 flex-1 rounded border border-[var(--border-hairline)] bg-white px-2.5 py-1 text-[12px] text-[var(--ink-primary)] outline-none focus:border-[var(--accent-primary)]"
              />
              <button
                type="submit"
                disabled={!charName.trim() || state.isSavingCharacter}
                className="pixel-btn-secondary shrink-0 rounded px-2.5 py-1 text-[11.5px] font-semibold disabled:opacity-50"
              >
                {state.isSavingCharacter ? "Saving..." : "Save character"}
              </button>
            </form>
          ) : null}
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
            PNG, JPG, or WebP — save to reuse without re-uploading
          </span>
        </button>
      )}
    </section>
  );
}
