"use client";

import { useStudio } from "@/components/StudioProvider";

export function TopBar() {
  const { state, actions, meta } = useStudio();
  const isOnline = meta.health?.status === "ok";

  return (
    <header className="h-14 border-b-[1.5px] border-[var(--border-ink)] bg-[var(--bg-surface)]">
      <div className="mx-auto flex h-full max-w-[1240px] items-center justify-between px-4 sm:px-6">
        <div className="flex items-center gap-3">
          <img
            src="/bitmotion-logo.png"
            alt="BitMotion logo"
            className="pixelated h-9 w-9 shrink-0 object-contain drop-shadow-[2px_2px_0px_#2563eb]"
          />
          <div className="flex items-baseline gap-2.5">
            <h1 className="font-pixel text-[14px] font-bold tracking-wide text-[var(--ink-primary)]">
              BITMOTION
            </h1>
            <div className="inline-flex rounded-md border border-[var(--border-hairline)] bg-[var(--bg-subtle)] p-0.5">
              <button
                type="button"
                onClick={() => actions.setViewMode("studio")}
                className={`font-pixel rounded-[4px] px-2.5 py-1 text-[10px] transition-colors ${
                  state.viewMode === "studio"
                    ? "border border-[var(--border-ink)] bg-white text-[var(--ink-primary)] shadow-[1px_1px_0px_#18181b]"
                    : "border border-transparent text-[var(--ink-secondary)] hover:text-[var(--ink-primary)]"
                }`}
              >
                STUDIO
              </button>
              <button
                type="button"
                onClick={() => actions.setViewMode("sandbox")}
                className={`font-pixel rounded-[4px] px-2.5 py-1 text-[10px] transition-colors ${
                  state.viewMode === "sandbox"
                    ? "border border-[var(--border-ink)] bg-[var(--accent-primary)] text-white shadow-[1px_1px_0px_#18181b]"
                    : "border border-transparent text-[var(--ink-secondary)] hover:text-[var(--ink-primary)]"
                }`}
              >
                PLAY SANDBOX
              </button>
            </div>
          </div>
        </div>

        <div className="flex items-center gap-2.5 text-[12px]">
          <span className="hidden font-mono text-[var(--ink-secondary)] md:inline">
            Est. ${meta.selectedModel.cost_usd.toFixed(3)} / 8F
          </span>
          <span className="hidden rounded-md border border-[var(--border-hairline)] bg-[var(--bg-canvas)] px-2.5 py-1 font-mono text-[11px] text-[var(--ink-secondary)] lg:inline">
            Spent ${state.totalCostUsd.toFixed(3)}
          </span>
          <div className="flex items-center gap-2 rounded-md border-[1.5px] border-[var(--border-ink)] bg-[var(--bg-canvas)] px-2.5 py-1 shadow-[2px_2px_0px_#d6d3c7]">
            <span
              className={`h-2 w-2 rounded-[1px] ${
                isOnline ? "bg-[var(--status-ok)]" : "bg-[var(--status-err)]"
              }`}
            />
            <span className="font-pixel text-[10px] text-[var(--ink-primary)]">
              {isOnline ? "API LIVE" : "OFFLINE"}
            </span>
          </div>
        </div>
      </div>
    </header>
  );
}
