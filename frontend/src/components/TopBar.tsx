"use client";

import { useStudio } from "@/components/StudioProvider";

export function TopBar() {
  const { state, meta } = useStudio();
  const isOnline = meta.health?.status === "ok";

  return (
    <header className="h-14 border-b border-[var(--border-hairline)] bg-[var(--bg-surface)]">
      <div className="mx-auto flex h-full max-w-[1240px] items-center justify-between px-4 sm:px-6">
        <div className="flex items-center gap-3">
          <div
            aria-hidden="true"
            className="grid h-7 w-7 grid-cols-2 grid-rows-2 gap-0.5 rounded-md bg-[var(--ink-primary)] p-1.5"
          >
            <span className="rounded-[1px] bg-white" />
            <span className="rounded-[1px] bg-white/40" />
            <span className="rounded-[1px] bg-white/40" />
            <span className="rounded-[1px] bg-[#60a5fa]" />
          </div>
          <div className="flex items-baseline gap-2.5">
            <h1 className="text-[15px] font-semibold tracking-[-0.01em] text-[var(--ink-primary)]">
              Sprite Studio
            </h1>
            <span className="hidden text-[13px] text-[var(--ink-secondary)] sm:inline">
              2D character reference to game sprite sheet
            </span>
          </div>
        </div>

        <div className="flex items-center gap-3 text-[12px]">
          <span className="hidden font-mono text-[var(--ink-secondary)] md:inline">
            Est. ${meta.selectedModel.cost_usd.toFixed(3)} / 8 frames
          </span>
          <span className="hidden rounded-full border border-[var(--border-hairline)] bg-[var(--bg-canvas)] px-2.5 py-1 font-mono text-[11px] text-[var(--ink-secondary)] lg:inline">
            Total spent ${state.totalCostUsd.toFixed(3)}
          </span>
          <div className="flex items-center gap-2 rounded-full border border-[var(--border-hairline)] bg-[var(--bg-canvas)] px-2.5 py-1">
            <span
              className={`h-2 w-2 rounded-full ${
                isOnline ? "bg-[var(--status-ok)]" : "bg-[var(--status-err)]"
              }`}
            />
            <span className="text-[12px] font-medium text-[var(--ink-secondary)]">
              {isOnline ? "FastAPI connected" : "Backend offline"}
            </span>
          </div>
        </div>
      </div>
    </header>
  );
}
