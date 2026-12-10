"use client";

import { useMemo, useState } from "react";
import { useStudio } from "@/components/StudioProvider";
import type { AnimationPreset } from "@/lib/api";

interface PackageModalProps {
  open: boolean;
  onClose: () => void;
  packPresets: AnimationPreset[];
}

export function PackageConfirmModal({
  open,
  onClose,
  packPresets,
}: PackageModalProps) {
  const { state, actions, meta } = useStudio();
  const [selectedIds, setSelectedIds] = useState<string[]>(() =>
    packPresets.map((p) => p.id)
  );
  const [skipDuplicates, setSkipDuplicates] = useState<boolean>(true);

  const dupInfo = useMemo(() => {
    const map = new Map<string, { isDuplicate: boolean; nextLabel: string }>();
    for (const p of packPresets) {
      map.set(p.id, actions.resolveDuplicateLabel(p.id));
    }
    return map;
  }, [packPresets, actions]);

  if (!open) return null;

  const chosen = packPresets.filter((p) => selectedIds.includes(p.id));
  const duplicateCount = chosen.filter((p) => dupInfo.get(p.id)?.isDuplicate).length;
  const runnable = skipDuplicates
    ? chosen.filter((p) => !dupInfo.get(p.id)?.isDuplicate)
    : chosen;
  const totalCost = runnable.length * meta.selectedModel.cost_usd;

  const toggle = (id: string) => {
    setSelectedIds((prev) =>
      prev.includes(id) ? prev.filter((x) => x !== id) : [...prev, id]
    );
  };

  const handleConfirm = () => {
    if (runnable.length === 0) return;
    onClose();
    void actions.generateBatch(chosen, { skipDuplicates });
  };

  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-label="Starter animation package confirmation"
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/45 p-4"
    >
      <div className="w-full max-w-lg rounded-lg border-[1.5px] border-[#18181b] bg-white p-5 shadow-[4px_4px_0px_#18181b]">
        <div className="mb-3 flex items-start justify-between gap-3">
          <div>
            <span className="font-pixel rounded-[3px] bg-[#fffbeb] px-1.5 py-0.5 text-[9.5px] font-bold text-[#92400e] border border-[#f59e0b]">
              COST WARNING · BATCH API
            </span>
            <h3 className="mt-1.5 text-[15px] font-semibold text-[var(--ink-primary)]">
              Generate Starter Animation Package
            </h3>
            <p className="mt-0.5 text-[12px] text-[var(--ink-secondary)]">
              Each animation calls <span className="font-mono">{meta.selectedModel.label}</span> once ({state.frameCount}F, {state.facing}).
            </p>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="rounded border-[1.5px] border-[#18181b] bg-white px-2.5 py-0.5 text-[13px] font-semibold text-[#18181b] hover:bg-[#eceae2]"
          >
            ×
          </button>
        </div>

        <div className="mb-3 grid grid-cols-2 gap-2">
          {packPresets.map((p) => {
            const checked = selectedIds.includes(p.id);
            const info = dupInfo.get(p.id);
            return (
              <label
                key={p.id}
                className={`flex cursor-pointer items-start gap-2 rounded-md border p-2 text-[12px] transition-colors ${
                  checked
                    ? "border-[var(--border-ink)] bg-[var(--bg-canvas)]"
                    : "border-[var(--border-hairline)] bg-white opacity-60"
                }`}
              >
                <input
                  type="checkbox"
                  checked={checked}
                  onChange={() => toggle(p.id)}
                  className="mt-0.5 accent-[var(--accent-primary)]"
                />
                <div className="min-w-0 flex-1">
                  <div className="font-semibold text-[var(--ink-primary)]">{p.label}</div>
                  {info?.isDuplicate ? (
                    <div className="mt-0.5 text-[10.5px] font-medium text-[#b45309]">
                      Already exists → {skipDuplicates ? "will skip" : `as "${info.nextLabel}"`}
                    </div>
                  ) : (
                    <div className="mt-0.5 font-mono text-[10.5px] text-[var(--ink-secondary)]">
                      ${meta.selectedModel.cost_usd.toFixed(3)}
                    </div>
                  )}
                </div>
              </label>
            );
          })}
        </div>

        {duplicateCount > 0 ? (
          <div className="mb-3 rounded-md border border-[#f59e0b] bg-[#fffbeb] p-2.5 text-[12px] text-[#92400e]">
            <p className="font-semibold">
              {duplicateCount} animation(s) already exist for this character.
            </p>
            <div className="mt-1.5 flex flex-wrap gap-3">
              <label className="flex cursor-pointer items-center gap-1.5">
                <input
                  type="radio"
                  name="dup-mode"
                  checked={skipDuplicates}
                  onChange={() => setSkipDuplicates(true)}
                  className="accent-[var(--accent-primary)]"
                />
                <span>Skip existing (save ${(duplicateCount * meta.selectedModel.cost_usd).toFixed(3)})</span>
              </label>
              <label className="flex cursor-pointer items-center gap-1.5">
                <input
                  type="radio"
                  name="dup-mode"
                  checked={!skipDuplicates}
                  onChange={() => setSkipDuplicates(false)}
                  className="accent-[var(--accent-primary)]"
                />
                <span>Generate anyway as &quot;name (2)&quot;</span>
              </label>
            </div>
          </div>
        ) : null}

        <div className="mb-4 flex items-center justify-between rounded-md border-[1.5px] border-[var(--border-ink)] bg-[var(--bg-canvas)] px-3 py-2">
          <span className="text-[12.5px] font-medium text-[var(--ink-secondary)]">
            Estimated total ({runnable.length} × ${meta.selectedModel.cost_usd.toFixed(3)})
          </span>
          <span className="font-pixel text-[14px] font-bold text-[var(--ink-primary)]">
            ${totalCost.toFixed(3)}
          </span>
        </div>

        <div className="flex items-center justify-end gap-2">
          <button
            type="button"
            onClick={onClose}
            className="rounded-md border-[1.5px] border-[#18181b] bg-white px-3.5 py-2 text-[12px] font-semibold text-[#18181b] shadow-[2px_2px_0px_#d6d3c7] hover:bg-[#eceae2]"
          >
            Cancel
          </button>
          <button
            type="button"
            disabled={runnable.length === 0}
            onClick={handleConfirm}
            className="rounded-md border-[1.5px] border-[#18181b] bg-[#2563eb] px-4 py-2 text-[12px] font-semibold text-white shadow-[2px_2px_0px_#18181b] hover:bg-[#1d4ed8] disabled:opacity-50"
          >
            Confirm &amp; Generate ({runnable.length})
          </button>
        </div>
      </div>
    </div>
  );
}

interface DuplicateModalProps {
  open: boolean;
  baseLabel: string;
  nextLabel: string;
  costUsd: number;
  onCancel: () => void;
  onConfirm: () => void;
}

export function DuplicateConfirmModal({
  open,
  baseLabel,
  nextLabel,
  costUsd,
  onCancel,
  onConfirm,
}: DuplicateModalProps) {
  if (!open) return null;

  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-label="Duplicate animation warning"
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/45 p-4"
    >
      <div className="w-full max-w-md rounded-lg border-[1.5px] border-[#18181b] bg-white p-5 shadow-[4px_4px_0px_#18181b]">
        <span className="font-pixel rounded-[3px] border border-[#f59e0b] bg-[#fffbeb] px-1.5 py-0.5 text-[9.5px] font-bold text-[#92400e]">
          DUPLICATE WARNING
        </span>
        <h3 className="mt-2 text-[15px] font-semibold text-[var(--ink-primary)]">
          Animation &quot;{baseLabel}&quot; already exists
        </h3>
        <p className="mt-1.5 text-[12.5px] leading-relaxed text-[var(--ink-secondary)]">
          This character already has a <strong className="text-[var(--ink-primary)]">{baseLabel}</strong> animation in history. Generating again will call the AI model (~<span className="font-mono">${costUsd.toFixed(3)}</span>) and save it as <strong className="text-[var(--ink-primary)]">&quot;{nextLabel}&quot;</strong>.
        </p>

        <div className="mt-4 flex items-center justify-end gap-2">
          <button
            type="button"
            onClick={onCancel}
            className="rounded-md border-[1.5px] border-[#18181b] bg-white px-3.5 py-2 text-[12px] font-semibold text-[#18181b] shadow-[2px_2px_0px_#d6d3c7] hover:bg-[#eceae2]"
          >
            Cancel
          </button>
          <button
            type="button"
            onClick={onConfirm}
            className="rounded-md border-[1.5px] border-[#18181b] bg-[#2563eb] px-4 py-2 text-[12px] font-semibold text-white shadow-[2px_2px_0px_#18181b] hover:bg-[#1d4ed8]"
          >
            Create as &quot;{nextLabel}&quot;
          </button>
        </div>
      </div>
    </div>
  );
}
