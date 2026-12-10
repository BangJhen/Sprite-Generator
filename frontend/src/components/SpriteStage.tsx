"use client";

import { useEffect, useState } from "react";
import { useStudio } from "@/components/StudioProvider";
import { assetUrl } from "@/lib/api";

type StageTab = "animation" | "frames" | "strip";

const TABS: { id: StageTab; label: string }[] = [
  { id: "animation", label: "Animation" },
  { id: "frames", label: "Frames (8)" },
  { id: "strip", label: "Sprite strip" },
];

async function downloadAssetFile(url: string, filename: string): Promise<void> {
  const res = await fetch(url);
  if (!res.ok) {
    throw new Error(`Download failed (${res.status})`);
  }
  const blob = await res.blob();
  const blobUrl = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = blobUrl;
  link.download = filename;
  document.body.appendChild(link);
  link.click();
  link.remove();
  window.setTimeout(() => URL.revokeObjectURL(blobUrl), 1000);
}

export function SpriteStage() {
  const { state, actions } = useStudio();
  const [tab, setTab] = useState<StageTab>("animation");
  const [isPlaying, setIsPlaying] = useState(true);
  const [frameIdx, setFrameIdx] = useState(0);
  const [zoom, setZoom] = useState<1 | 2 | 3>(1);
  const [isFullscreen, setIsFullscreen] = useState(false);
  const [loadingBlocks, setLoadingBlocks] = useState(1);
  const [downloading, setDownloading] = useState<string | null>(null);

  const handleDownload = async (key: string, path: string, filename: string) => {
    setDownloading(key);
    try {
      await downloadAssetFile(assetUrl(path), filename);
    } finally {
      setDownloading(null);
    }
  };

  const result = state.result;
  const frameCount = result?.frame_count ?? 0;

  useEffect(() => {
    if (!result || !isPlaying || tab !== "animation" || frameCount <= 1) return;
    const ms = Math.max(40, Math.round(1000 / result.fps));
    const id = window.setInterval(() => {
      setFrameIdx((prev) => (prev + 1) % frameCount);
    }, ms);
    return () => window.clearInterval(id);
  }, [result, isPlaying, tab, frameCount]);

  useEffect(() => {
    if (!isFullscreen) return;
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === "Escape") {
        setIsFullscreen(false);
      } else if (e.key === " " && tab === "animation") {
        e.preventDefault();
        setIsPlaying((p) => !p);
      }
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [isFullscreen, tab]);

  useEffect(() => {
    if (!state.isGenerating) return;
    const id = window.setInterval(() => {
      setLoadingBlocks((prev) => (prev >= 8 ? 1 : prev + 1));
    }, 240);
    return () => window.clearInterval(id);
  }, [state.isGenerating]);

  if (state.isGenerating) {
    return (
      <section className="pixel-card flex min-h-[540px] flex-col items-center justify-center rounded-lg p-8 text-center">
        <div className="mb-5 grid grid-cols-4 gap-1.5 rounded-md border-[1.5px] border-[var(--border-ink)] bg-[var(--bg-canvas)] p-3 shadow-[3px_3px_0px_#d6d3c7]">
          {Array.from({ length: 8 }).map((_, i) => {
            const filled = i < loadingBlocks;
            return (
              <span
                key={i}
                className={`h-4 w-4 rounded-[1px] border transition-colors duration-100 ${
                  filled
                    ? "border-[var(--border-ink)] bg-[var(--accent-primary)]"
                    : "border-[#d6d3c7] bg-[#eceae2]"
                }`}
              />
            );
          })}
        </div>
        <p className="font-pixel text-[13px] font-bold text-[var(--ink-primary)]">
          {state.batchProgress
            ? `PACK ${state.batchProgress.current}/${state.batchProgress.total}: ${state.batchProgress.label.toUpperCase()}`
            : `RENDERING ${state.frameCount} FRAMES...`}
        </p>
        <p className="mt-1.5 font-mono text-[12px] text-[var(--ink-secondary)]">
          {state.elapsedSeconds}s elapsed · slicing &amp; foot-anchoring locally
        </p>
      </section>
    );
  }

  if (!result) {
    return (
      <section className="pixel-card flex min-h-[540px] flex-col items-center justify-center rounded-lg p-8 text-center">
        <div className="pixel-checkerboard relative mb-5 flex h-32 w-44 items-center justify-center rounded-md border-[1.5px] border-[var(--border-ink)] shadow-[3px_3px_0px_#d6d3c7]">
          <span className="pointer-events-none absolute left-1.5 top-1.5 h-2 w-2 border-l-2 border-t-2 border-[var(--border-ink)]/50" />
          <span className="pointer-events-none absolute right-1.5 top-1.5 h-2 w-2 border-r-2 border-t-2 border-[var(--border-ink)]/50" />
          <span className="pointer-events-none absolute bottom-1.5 left-1.5 h-2 w-2 border-b-2 border-l-2 border-[var(--border-ink)]/50" />
          <span className="pointer-events-none absolute bottom-1.5 right-1.5 h-2 w-2 border-b-2 border-r-2 border-[var(--border-ink)]/50" />
          <div className="grid grid-cols-4 gap-2">
            {Array.from({ length: 8 }).map((_, i) => (
              <svg
                key={i}
                width="20"
                height="20"
                viewBox="0 0 8 8"
                shapeRendering="crispEdges"
                style={{ animationDelay: `${i * 140}ms` }}
                className="animate-pixel-block"
              >
                <rect x="2" y="1" width="4" height="1" fill="#18181b" />
                <rect x="1" y="2" width="6" height="4" fill={i % 2 === 0 ? "#2563eb" : "#10b981"} />
                <rect x="2" y="3" width="1" height="1" fill="#ffffff" />
                <rect x="5" y="3" width="1" height="1" fill="#ffffff" />
                <rect x="2" y="6" width="4" height="1" fill="#18181b" />
              </svg>
            ))}
          </div>
        </div>
        <h2 className="font-pixel text-[14px] font-bold text-[var(--ink-primary)]">
          READY TO ANIMATE
        </h2>
        <p className="mt-2 max-w-sm text-[13px] leading-relaxed text-[var(--ink-secondary)]">
          Upload a character PNG on the left, pick a General, Non-humanoid, or Weapon motion,
          and export transparent 8-frame RGBA sprites plus engine JSON.
        </p>
      </section>
    );
  }

  const safeIdx = frameIdx % Math.max(1, result.frame_urls.length);
  const currentFrameUrl = assetUrl(result.frame_urls[safeIdx]);

  return (
    <section className="pixel-card flex min-h-[540px] flex-col overflow-hidden rounded-lg">
      <div className="flex flex-wrap items-center justify-between gap-2 border-b-[1.5px] border-[var(--border-ink)] bg-[var(--bg-surface)] px-4 py-3">
        <div className="inline-flex rounded-md border border-[var(--border-hairline)] bg-[var(--bg-subtle)] p-0.5">
          {TABS.map((t) => {
            const active = tab === t.id;
            return (
              <button
                key={t.id}
                type="button"
                onClick={() => setTab(t.id)}
                className={`rounded-[4px] px-3 py-1 text-[12px] font-medium transition-colors ${
                  active
                    ? "border border-[var(--border-ink)] bg-white text-[var(--ink-primary)] shadow-[1px_1px_0px_#18181b]"
                    : "border border-transparent text-[var(--ink-secondary)] hover:text-[var(--ink-primary)]"
                }`}
              >
                {t.id === "frames" ? `Frames (${result.frame_count})` : t.label}
              </button>
            );
          })}
        </div>

        <div className="flex flex-wrap items-center gap-2 font-mono text-[12px] text-[var(--ink-secondary)]">
          {result.cached ? (
            <span className="font-pixel rounded-[3px] border border-[#047857] bg-[#ecfdf5] px-2 py-0.5 text-[9.5px] text-[#047857]">
              CACHED $0
            </span>
          ) : result.source === "mirror" ? (
            <span className="font-pixel rounded-[3px] border border-[#047857] bg-[#ecfdf5] px-2 py-0.5 text-[9.5px] text-[#047857]">
              MIRROR $0
            </span>
          ) : null}
          <button
            type="button"
            disabled={state.isMirroring}
            title="Flip this sprite sheet horizontally in place (fixes wrong AI facing without creating a duplicate)"
            onClick={() => void actions.flipCurrentInPlace()}
            className="pixel-btn-secondary rounded-md px-2.5 py-1 font-sans text-[12px] font-medium disabled:opacity-50"
          >
            {state.isMirroring ? "Flipping..." : "Flip In-Place (Free)"}
          </button>
          <button
            type="button"
            onClick={() => setIsFullscreen(true)}
            className="pixel-btn-secondary rounded-md px-2.5 py-1 font-sans text-[12px] font-medium"
          >
            Fullscreen
          </button>
          <span>{result.elapsed_seconds}s</span>
          <span>{result.fps}fps</span>
        </div>
      </div>

      <div className="pixel-checkerboard relative flex flex-1 items-center justify-center overflow-auto p-6">
        <span className="pointer-events-none absolute left-3 top-3 h-3 w-3 border-l-2 border-t-2 border-[var(--border-ink)]/30" />
        <span className="pointer-events-none absolute right-3 top-3 h-3 w-3 border-r-2 border-t-2 border-[var(--border-ink)]/30" />
        <span className="pointer-events-none absolute bottom-3 left-3 h-3 w-3 border-b-2 border-l-2 border-[var(--border-ink)]/30" />
        <span className="pointer-events-none absolute bottom-3 right-3 h-3 w-3 border-b-2 border-r-2 border-[var(--border-ink)]/30" />
        {tab === "animation" ? (
          <img
            src={currentFrameUrl}
            alt={`Frame ${safeIdx + 1}`}
            style={{ transform: `scale(${zoom})` }}
            className="pixelated max-h-[300px] max-w-[300px] object-contain transition-transform"
          />
        ) : null}

        {tab === "frames" ? (
          <div className="grid w-full max-w-[700px] grid-cols-2 gap-3 sm:grid-cols-4">
            {result.frame_urls.map((url, idx) => (
              <button
                key={url}
                type="button"
                onClick={() => {
                  setFrameIdx(idx);
                  setIsPlaying(false);
                  setTab("animation");
                }}
                className="flex flex-col items-center rounded-lg border border-[var(--border-hairline)] bg-white/90 p-2.5 transition-colors hover:border-[var(--accent-primary)]"
              >
                <img
                  src={assetUrl(url)}
                  alt={`Frame ${idx + 1}`}
                  className="pixelated h-24 w-24 object-contain"
                />
                <span className="mt-1.5 font-mono text-[11px] text-[var(--ink-secondary)]">
                  #{idx + 1}
                </span>
              </button>
            ))}
          </div>
        ) : null}

        {tab === "strip" ? (
          <div className="w-full overflow-x-auto rounded-lg border border-[var(--border-hairline)] bg-white/80 p-4">
            <img
              src={assetUrl(result.spritesheet_url)}
              alt="Horizontal transparent sprite sheet"
              className="pixelated mx-auto h-36 max-w-none object-contain"
            />
          </div>
        ) : null}
      </div>

      {tab === "animation" ? (
        <div className="flex flex-wrap items-center gap-3 border-t border-[var(--border-hairline)] bg-[var(--bg-surface)] px-4 py-2.5">
          <button
            type="button"
            onClick={() => setIsPlaying((p) => !p)}
            className="rounded-md border border-[var(--border-hairline)] bg-[var(--bg-canvas)] px-3 py-1 text-[12px] font-medium text-[var(--ink-primary)] hover:bg-[var(--bg-subtle)]"
          >
            {isPlaying ? "Pause" : "Play"}
          </button>

          <input
            type="range"
            min={0}
            max={Math.max(0, result.frame_count - 1)}
            value={safeIdx}
            onChange={(e) => {
              setIsPlaying(false);
              setFrameIdx(Number(e.target.value));
            }}
            aria-label="Scrub animation frame"
            className="min-w-[140px] flex-1 accent-[var(--accent-primary)]"
          />

          <span className="font-mono text-[12px] text-[var(--ink-secondary)]">
            F{safeIdx + 1}/{result.frame_count}
          </span>

          <label className="flex items-center gap-1.5 font-mono text-[11.5px] text-[var(--ink-secondary)]">
            <span>{result.fps}fps</span>
            <input
              type="range"
              min={4}
              max={20}
              step={1}
              value={result.fps}
              onChange={(e) => void actions.retimeCurrentFps(Number(e.target.value))}
              aria-label="Adjust playback FPS for this sprite sheet"
              className="w-20 accent-[var(--accent-primary)]"
            />
          </label>

          <div className="inline-flex rounded-md bg-[var(--bg-subtle)] p-0.5">
            {([1, 2, 3] as const).map((z) => (
              <button
                key={z}
                type="button"
                onClick={() => setZoom(z)}
                className={`rounded px-2 py-0.5 font-mono text-[11px] ${
                  zoom === z
                    ? "bg-white font-medium text-[var(--ink-primary)]"
                    : "text-[var(--ink-secondary)]"
                }`}
              >
                {z}x
              </button>
            ))}
          </div>
        </div>
      ) : null}

      <div className="flex flex-wrap items-center justify-between gap-2 border-t border-[var(--border-hairline)] bg-[var(--bg-canvas)] px-4 py-3">
        <span className="font-mono text-[12px] text-[var(--ink-secondary)]">
          Job {result.job_id}
        </span>
        <div className="flex flex-wrap items-center gap-2">
          <button
            type="button"
            disabled={downloading === "png"}
            onClick={() =>
              void handleDownload(
                "png",
                result.spritesheet_url,
                `${result.label}_spritesheet.png`
              )
            }
            className="pixel-btn-primary rounded-md px-3 py-1.5 text-[12px] font-semibold disabled:opacity-60"
          >
            {downloading === "png" ? "Downloading..." : "Download spritesheet.png"}
          </button>
          <button
            type="button"
            disabled={downloading === "json"}
            onClick={() =>
              void handleDownload(
                "json",
                result.spritesheet_json_url,
                `${result.label}_spritesheet.json`
              )
            }
            className="pixel-btn-secondary rounded-md px-3 py-1.5 text-[12px] font-medium disabled:opacity-60"
          >
            {downloading === "json" ? "Downloading..." : "Download JSON"}
          </button>
          <button
            type="button"
            disabled={downloading === "gif"}
            onClick={() =>
              void handleDownload(
                "gif",
                result.preview_gif_url,
                `${result.label}_preview.gif`
              )
            }
            className="pixel-btn-secondary rounded-md px-3 py-1.5 text-[12px] font-medium disabled:opacity-60"
          >
            {downloading === "gif" ? "Downloading..." : "Download GIF"}
          </button>
        </div>
      </div>

      {isFullscreen ? (
        <div
          role="dialog"
          aria-modal="true"
          aria-label="Fullscreen sprite preview"
          className="fixed inset-0 z-50 flex flex-col bg-[var(--bg-surface)]"
        >
          <div className="flex flex-wrap items-center justify-between gap-3 border-b border-[var(--border-hairline)] px-5 py-3">
            <div className="flex items-center gap-3">
              <span className="text-[14px] font-semibold text-[var(--ink-primary)]">
                {result.label}
              </span>
              <span className="font-mono text-[12px] text-[var(--ink-secondary)]">
                {result.facing} · {result.fps} fps · {result.frame_count} frames
              </span>
            </div>

            <div className="inline-flex rounded-lg bg-[var(--bg-subtle)] p-1">
              {TABS.map((t) => {
                const active = tab === t.id;
                return (
                  <button
                    key={t.id}
                    type="button"
                    onClick={() => setTab(t.id)}
                    className={`rounded-md px-3 py-1 text-[12px] font-medium transition-colors ${
                      active
                        ? "bg-white text-[var(--ink-primary)] shadow-xs"
                        : "text-[var(--ink-secondary)] hover:text-[var(--ink-primary)]"
                    }`}
                  >
                    {t.id === "frames" ? `Frames (${result.frame_count})` : t.label}
                  </button>
                );
              })}
            </div>

            <button
              type="button"
              onClick={() => setIsFullscreen(false)}
              className="rounded-md bg-[var(--ink-primary)] px-3 py-1.5 text-[12px] font-medium text-white hover:bg-black"
            >
              Exit fullscreen (Esc)
            </button>
          </div>

          <div className="pixel-checkerboard relative flex flex-1 items-center justify-center overflow-auto p-8">
            {tab === "animation" ? (
              <img
                src={currentFrameUrl}
                alt={`Fullscreen frame ${safeIdx + 1}`}
                style={{ transform: `scale(${zoom})` }}
                className="pixelated max-h-[68vh] max-w-[80vw] object-contain transition-transform"
              />
            ) : null}

            {tab === "frames" ? (
              <div className="grid w-full max-w-[1100px] grid-cols-2 gap-4 sm:grid-cols-4">
                {result.frame_urls.map((url, idx) => (
                  <button
                    key={url}
                    type="button"
                    onClick={() => {
                      setFrameIdx(idx);
                      setIsPlaying(false);
                      setTab("animation");
                    }}
                    className="flex flex-col items-center rounded-xl border border-[var(--border-hairline)] bg-white/90 p-4 transition-colors hover:border-[var(--accent-primary)]"
                  >
                    <img
                      src={assetUrl(url)}
                      alt={`Fullscreen frame ${idx + 1}`}
                      className="pixelated h-40 w-40 object-contain"
                    />
                    <span className="mt-2 font-mono text-[12px] text-[var(--ink-secondary)]">
                      Frame #{idx + 1}
                    </span>
                  </button>
                ))}
              </div>
            ) : null}

            {tab === "strip" ? (
              <div className="w-full max-w-[92vw] overflow-x-auto rounded-xl border border-[var(--border-hairline)] bg-white/90 p-6">
                <img
                  src={assetUrl(result.spritesheet_url)}
                  alt="Fullscreen sprite sheet strip"
                  className="pixelated mx-auto h-56 max-w-none object-contain"
                />
              </div>
            ) : null}
          </div>

          {tab === "animation" ? (
            <div className="flex flex-wrap items-center gap-4 border-t border-[var(--border-hairline)] bg-[var(--bg-surface)] px-5 py-3">
              <button
                type="button"
                onClick={() => setIsPlaying((p) => !p)}
                className="rounded-md border border-[var(--border-hairline)] bg-[var(--bg-canvas)] px-3 py-1.5 text-[12px] font-medium text-[var(--ink-primary)] hover:bg-[var(--bg-subtle)]"
              >
                {isPlaying ? "Pause (Space)" : "Play (Space)"}
              </button>

              <input
                type="range"
                min={0}
                max={Math.max(0, result.frame_count - 1)}
                value={safeIdx}
                onChange={(e) => {
                  setIsPlaying(false);
                  setFrameIdx(Number(e.target.value));
                }}
                aria-label="Scrub fullscreen animation frame"
                className="min-w-[180px] flex-1 accent-[var(--accent-primary)]"
              />

              <span className="font-mono text-[12px] text-[var(--ink-secondary)]">
                Frame {safeIdx + 1} / {result.frame_count}
              </span>

              <label className="flex items-center gap-1.5 font-mono text-[12px] text-[var(--ink-secondary)]">
                <span>{result.fps}fps</span>
                <input
                  type="range"
                  min={4}
                  max={20}
                  step={1}
                  value={result.fps}
                  onChange={(e) => void actions.retimeCurrentFps(Number(e.target.value))}
                  aria-label="Adjust fullscreen playback FPS"
                  className="w-24 accent-[var(--accent-primary)]"
                />
              </label>

              <div className="inline-flex rounded-md bg-[var(--bg-subtle)] p-0.5">
                {([1, 2, 3] as const).map((z) => (
                  <button
                    key={z}
                    type="button"
                    onClick={() => setZoom(z)}
                    className={`rounded px-2.5 py-1 font-mono text-[11px] ${
                      zoom === z
                        ? "bg-white font-medium text-[var(--ink-primary)]"
                        : "text-[var(--ink-secondary)]"
                    }`}
                  >
                    {z}x
                  </button>
                ))}
              </div>
            </div>
          ) : null}
        </div>
      ) : null}
    </section>
  );
}
