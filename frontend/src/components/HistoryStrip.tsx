"use client";

import { useStudio } from "@/components/StudioProvider";
import { assetUrl } from "@/lib/api";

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

export function HistoryStrip() {
  const { state, actions } = useStudio();

  if (state.history.length === 0) {
    return null;
  }

  return (
    <section className="pixel-card rounded-lg p-3.5">
      <div className="mb-2.5 flex items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <span className="font-pixel rounded-[3px] bg-[var(--ink-primary)] px-1.5 py-0.5 text-[9px] text-white">
            LOG
          </span>
          <h2 className="text-[13px] font-semibold text-[var(--ink-primary)]">
            Generation history
          </h2>
          <span className="rounded border border-[var(--border-hairline)] bg-[var(--bg-canvas)] px-1.5 py-0.5 font-mono text-[10.5px] text-[var(--ink-secondary)]">
            {state.history.length}
          </span>
        </div>
        <span className="hidden text-[11.5px] text-[var(--ink-secondary)] sm:inline">
          Click any tile to restore input &amp; output
        </span>
      </div>

      <div className="grid max-h-[270px] grid-cols-2 gap-2 overflow-y-auto pr-0.5 sm:grid-cols-3 xl:grid-cols-4">
        {state.history.map((item) => {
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
              className={`group relative flex cursor-pointer flex-col gap-1.5 rounded-md border-[1.5px] p-2 text-left transition-all ${
                isActive
                  ? "border-[var(--accent-primary)] bg-[#eff6ff]/60 shadow-[2px_2px_0px_#2563eb]"
                  : "border-[var(--border-hairline)] bg-[var(--bg-canvas)] hover:border-[var(--border-ink)] hover:bg-white hover:shadow-[2px_2px_0px_#d6d3c7]"
              }`}
            >
              <div className="flex items-center justify-center gap-1 pt-0.5">
                <div className="pixel-checkerboard flex h-11 w-11 shrink-0 items-center justify-center overflow-hidden rounded border border-[var(--border-hairline)]">
                  <img
                    src={assetUrl(item.reference_url)}
                    alt={`Input ${item.reference_filename}`}
                    className="pixelated max-h-9 max-w-9 object-contain"
                  />
                </div>
                <span className="text-[10px] text-[var(--ink-secondary)]">→</span>
                <div className="pixel-checkerboard flex h-11 w-11 shrink-0 items-center justify-center overflow-hidden rounded border border-[var(--border-hairline)]">
                  <img
                    src={assetUrl(item.preview_gif_url)}
                    alt={`Output ${item.label}`}
                    className="pixelated max-h-9 max-w-9 object-contain"
                  />
                </div>
              </div>

              <div className="min-w-0">
                <div className="flex items-center justify-between gap-1">
                  <span className="truncate text-[12px] font-medium text-[var(--ink-primary)]">
                    {item.label}
                  </span>
                  <span className="shrink-0 font-mono text-[10px] text-[var(--ink-secondary)]">
                    {formatShortTime(item.created_at)}
                  </span>
                </div>
                <div className="mt-0.5 flex items-center justify-between gap-1 font-mono text-[10.5px] text-[var(--ink-secondary)]">
                  <span className="truncate">
                    {item.facing} · {item.fps}fps
                  </span>
                  {isFree ? (
                    <span className="shrink-0 rounded bg-[#ecfdf5] px-1 text-[9.5px] text-[#047857]">
                      $0
                    </span>
                  ) : null}
                </div>
              </div>

              <button
                type="button"
                aria-label={`Delete history ${item.label}`}
                onClick={(e) => {
                  e.stopPropagation();
                  void actions.deleteHistoryItem(item.job_id);
                }}
                className="absolute right-1 top-1 flex h-5 w-5 items-center justify-center rounded text-[12px] text-[var(--ink-secondary)] opacity-0 transition-opacity hover:bg-red-50 hover:text-[var(--status-err)] group-hover:opacity-100 focus:opacity-100"
              >
                ×
              </button>
            </div>
          );
        })}
      </div>
    </section>
  );
}
