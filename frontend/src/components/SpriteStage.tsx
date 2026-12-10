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

  if (state.isGenerating) {
    return (
      <section className="flex min-h-[540px] flex-col items-center justify-center rounded-xl border border-[var(--border-hairline)] bg-[var(--bg-surface)] p-8 text-center">
        <div className="h-8 w-8 animate-spin rounded-full border-2 border-[var(--border-hairline)] border-t-[var(--accent-primary)]" />
        <p className="mt-4 text-[14px] font-medium text-[var(--ink-primary)]">
          Generating 8-frame sprite sheet
        </p>
        <p className="mt-1 font-mono text-[12px] text-[var(--ink-secondary)]">
          {state.elapsedSeconds}s elapsed · slicing & aligning automatically
        </p>
      </section>
    );
  }

  if (!result) {
    return (
      <section className="flex min-h-[540px] flex-col items-center justify-center rounded-xl border border-[var(--border-hairline)] bg-[var(--bg-surface)] p-8 text-center">
        <div className="pixel-checkerboard mb-5 flex h-28 w-28 items-center justify-center rounded-xl border border-[var(--border-hairline)]">
          <div className="grid grid-cols-4 gap-1 opacity-40">
            {Array.from({ length: 8 }).map((_, i) => (
              <span
                key={i}
                className="h-3.5 w-3.5 rounded-[2px] bg-[var(--ink-secondary)]"
              />
            ))}
          </div>
        </div>
        <h2 className="text-[15px] font-semibold text-[var(--ink-primary)]">
          Ready to animate your sprite
        </h2>
        <p className="mt-1.5 max-w-sm text-[13px] leading-relaxed text-[var(--ink-secondary)]">
          Upload a character PNG on the left, pick or write an 8-frame motion,
          and export transparent RGBA frames plus engine metadata.
        </p>
      </section>
    );
  }

  const safeIdx = frameIdx % Math.max(1, result.frame_urls.length);
  const currentFrameUrl = assetUrl(result.frame_urls[safeIdx]);

  return (
    <section className="flex min-h-[540px] flex-col overflow-hidden rounded-xl border border-[var(--border-hairline)] bg-[var(--bg-surface)]">
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[var(--border-hairline)] px-4 py-3">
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
                {t.label}
              </button>
            );
          })}
        </div>

        <div className="flex flex-wrap items-center gap-2.5 font-mono text-[12px] text-[var(--ink-secondary)]">
          {result.cached ? (
            <span className="rounded-full bg-[#ecfdf5] px-2 py-0.5 text-[11px] font-medium text-[#047857]">
              Cached · $0.00
            </span>
          ) : result.source === "mirror" ? (
            <span className="rounded-full bg-[#ecfdf5] px-2 py-0.5 text-[11px] font-medium text-[#047857]">
              Mirrored · $0.00
            </span>
          ) : null}
          <button
            type="button"
            disabled={state.isMirroring}
            onClick={() => void actions.mirrorCurrent()}
            className="rounded-md border border-[var(--border-hairline)] bg-[var(--bg-canvas)] px-2.5 py-1 font-sans text-[12px] font-medium text-[var(--ink-primary)] transition-colors hover:bg-[var(--bg-subtle)] disabled:opacity-50"
          >
            {state.isMirroring ? "Flipping..." : "Flip Left/Right (Free)"}
          </button>
          <button
            type="button"
            onClick={() => setIsFullscreen(true)}
            className="rounded-md border border-[var(--border-hairline)] bg-[var(--bg-canvas)] px-2.5 py-1 font-sans text-[12px] font-medium text-[var(--ink-primary)] transition-colors hover:bg-[var(--bg-subtle)]"
          >
            Fullscreen
          </button>
          <span>{result.elapsed_seconds}s</span>
          <span>{result.fps} fps</span>
          <span>{result.model.split("/").pop()}</span>
        </div>
      </div>

      <div className="pixel-checkerboard relative flex flex-1 items-center justify-center overflow-auto p-6">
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
            Frame {safeIdx + 1} / {result.frame_count}
          </span>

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
            className="rounded-md bg-[var(--ink-primary)] px-3 py-1.5 text-[12px] font-medium text-white hover:bg-black disabled:opacity-60"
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
            className="rounded-md border border-[var(--border-hairline)] bg-white px-3 py-1.5 text-[12px] font-medium text-[var(--ink-primary)] hover:bg-[var(--bg-subtle)] disabled:opacity-60"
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
            className="rounded-md border border-[var(--border-hairline)] bg-white px-3 py-1.5 text-[12px] font-medium text-[var(--ink-primary)] hover:bg-[var(--bg-subtle)] disabled:opacity-60"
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
                    {t.label}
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
