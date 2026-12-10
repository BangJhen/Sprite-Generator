"use client";

import { useMemo, useState } from "react";
import { useStudio } from "@/components/StudioProvider";
import { assetUrl, characterPackageUrl } from "@/lib/api";

function formatShortTime(iso: string): string {
  try {
    const d = new Date(iso);
    return d.toLocaleTimeString([], {
      hour: "2-digit",
      minute: "2-digit",
      hour12: false,
    });
  } catch {
    return "";
  }
}

async function downloadZip(url: string, filename: string): Promise<void> {
  const res = await fetch(url);
  if (!res.ok) throw new Error(`Download failed (${res.status})`);
  const blob = await res.blob();
  const blobUrl = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = blobUrl;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  a.remove();
  window.setTimeout(() => URL.revokeObjectURL(blobUrl), 1000);
}

export function HistoryStrip() {
  const { state, actions } = useStudio();
  const [filterCharId, setFilterCharId] = useState<string>("all");
  const [downloadingPkg, setDownloadingPkg] = useState(false);

  const filteredHistory = useMemo(() => {
    if (filterCharId === "all") return state.history;
    return state.history.filter((item) => item.character_id === filterCharId);
  }, [state.history, filterCharId]);

  const activeFilterChar = useMemo(
    () => state.characters.find((c) => c.character_id === filterCharId) ?? null,
    [state.characters, filterCharId]
  );

  if (state.history.length === 0 && state.characters.length === 0) {
    return null;
  }

  const handleDownloadPackage = async () => {
    if (!activeFilterChar || downloadingPkg) return;
    setDownloadingPkg(true);
    try {
      const slug = activeFilterChar.name.toLowerCase().replace(/[^a-z0-9_-]+/g, "_") || "character";
      await downloadZip(
        characterPackageUrl(activeFilterChar.character_id),
        `${slug}_sprite_package.zip`
      );
    } finally {
      setDownloadingPkg(false);
    }
  };

  return (
    <section className="pixel-card rounded-lg p-4">
      <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <span className="font-pixel rounded-[3px] bg-[var(--ink-primary)] px-1.5 py-0.5 text-[9px] text-white">
            LOG
          </span>
          <h2 className="text-[13.5px] font-semibold text-[var(--ink-primary)]">
            Generation history
          </h2>
          <span className="rounded border border-[var(--border-hairline)] bg-[var(--bg-canvas)] px-1.5 py-0.5 font-mono text-[10.5px] text-[var(--ink-secondary)]">
            {filteredHistory.length}
          </span>
        </div>

        {activeFilterChar ? (
          <button
            type="button"
            disabled={downloadingPkg || filteredHistory.length === 0}
            onClick={() => void handleDownloadPackage()}
            className="pixel-btn-primary rounded-md bg-[var(--accent-primary)] px-2.5 py-1 text-[11.5px] font-semibold text-white disabled:opacity-50"
          >
            {downloadingPkg
              ? "Packing ZIP..."
              : `Export ${activeFilterChar.name} Package (.zip)`}
          </button>
        ) : (
          <span className="hidden text-[11.5px] text-[var(--ink-secondary)] sm:inline">
            Click any tile to restore input &amp; output
          </span>
        )}
      </div>

      {state.characters.length > 0 ? (
        <div className="mb-3 flex flex-wrap items-center gap-1.5">
          <button
            type="button"
            onClick={() => setFilterCharId("all")}
            className={`rounded-[4px] border px-2 py-0.5 text-[11.5px] font-medium transition-colors ${
              filterCharId === "all"
                ? "border-[var(--border-ink)] bg-[var(--ink-primary)] text-white"
                : "border-[var(--border-hairline)] bg-[var(--bg-canvas)] text-[var(--ink-secondary)] hover:border-[var(--border-ink)]"
            }`}
          >
            All ({state.history.length})
          </button>
          {state.characters.map((c) => {
            const selected = filterCharId === c.character_id;
            return (
              <button
                key={c.character_id}
                type="button"
                onClick={() => setFilterCharId(c.character_id)}
                className={`rounded-[4px] border px-2 py-0.5 text-[11.5px] font-medium transition-colors ${
                  selected
                    ? "border-[var(--border-ink)] bg-[var(--ink-primary)] text-white"
                    : "border-[var(--border-hairline)] bg-[var(--bg-canvas)] text-[var(--ink-secondary)] hover:border-[var(--border-ink)]"
                }`}
              >
                {c.name} ({c.animation_count})
              </button>
            );
          })}
        </div>
      ) : null}

      {filteredHistory.length === 0 ? (
        <p className="rounded-md border border-dashed border-[var(--border-hairline)] bg-[var(--bg-canvas)] py-6 text-center text-[12px] text-[var(--ink-secondary)]">
          No animations saved for this character yet.
        </p>
      ) : (
        <div className="grid max-h-[460px] grid-cols-2 gap-3 overflow-y-auto pr-1 sm:grid-cols-3">
          {filteredHistory.map((item) => {
            const isActive = state.result?.job_id === item.job_id;
            const isFree = item.source === "mirror" || item.cached;
            return (
              <div
                key={item.job_id}
                title={item.prompt}
                onClick={() => actions.selectHistoryItem(item)}
                role="button"
                tabIndex={0}
                onKeyDown={(e) => {
                  if (e.key === "Enter" || e.key === " ") {
                    e.preventDefault();
                    actions.selectHistoryItem(item);
                  }
                }}
                className={`group relative flex aspect-square cursor-pointer flex-col justify-between rounded-md border-[1.5px] p-2.5 text-left transition-all ${
                  isActive
                    ? "border-[var(--accent-primary)] bg-[#eff6ff]/60 shadow-[3px_3px_0px_#2563eb]"
                    : "border-[var(--border-hairline)] bg-[var(--bg-canvas)] hover:border-[var(--border-ink)] hover:bg-white hover:shadow-[3px_3px_0px_#d6d3c7]"
                }`}
              >
                <div className="pixel-checkerboard relative flex flex-1 items-center justify-center overflow-hidden rounded border border-[var(--border-hairline)]">
                  <img
                    src={assetUrl(item.preview_gif_url)}
                    alt={`Output ${item.label}`}
                    className="pixelated max-h-[82%] max-w-[82%] object-contain"
                  />
                  <div
                    title={`Input: ${item.reference_filename}`}
                    className="absolute bottom-1.5 left-1.5 flex h-9 w-9 items-center justify-center overflow-hidden rounded border-[1.5px] border-[var(--border-ink)] bg-white/95 shadow-[1px_1px_0px_#18181b]"
                  >
                    <img
                      src={assetUrl(item.reference_url)}
                      alt={`Input ${item.reference_filename}`}
                      className="pixelated max-h-7 max-w-7 object-contain"
                    />
                  </div>
                  {isFree ? (
                    <span className="font-pixel absolute right-1.5 bottom-1.5 rounded-[3px] border border-[#047857] bg-[#ecfdf5] px-1.5 py-0.5 text-[9px] text-[#047857]">
                      $0
                    </span>
                  ) : null}
                </div>

                <div className="mt-2 min-w-0">
                  <div className="flex items-center justify-between gap-1.5">
                    <span className="truncate text-[12.5px] font-semibold text-[var(--ink-primary)]">
                      {item.character_name ? `${item.character_name} · ${item.label}` : item.label}
                    </span>
                    <span className="shrink-0 font-mono text-[10.5px] text-[var(--ink-secondary)]">
                      {formatShortTime(item.created_at)}
                    </span>
                  </div>
                  <div className="mt-0.5 truncate font-mono text-[11px] text-[var(--ink-secondary)]">
                    {item.facing} · {item.frame_count}F · {item.fps}fps
                  </div>
                </div>

                <button
                  type="button"
                  aria-label={`Delete history ${item.label}`}
                  onClick={(e) => {
                    e.stopPropagation();
                    void actions.deleteHistoryItem(item.job_id);
                  }}
                  className="absolute right-2 top-2 flex h-6 w-6 items-center justify-center rounded border border-[var(--border-hairline)] bg-white/90 text-[13px] text-[var(--ink-secondary)] opacity-0 transition-opacity hover:border-[var(--status-err)] hover:bg-red-50 hover:text-[var(--status-err)] group-hover:opacity-100 focus:opacity-100"
                >
                  ×
                </button>
              </div>
            );
          })}
        </div>
      )}
    </section>
  );
}
