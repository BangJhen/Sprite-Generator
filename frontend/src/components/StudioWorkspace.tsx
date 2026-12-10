"use client";

import { AnimationComposer } from "@/components/AnimationComposer";
import { CharacterUploader } from "@/components/CharacterUploader";
import { HistoryStrip } from "@/components/HistoryStrip";
import { PixelSandbox } from "@/components/PixelSandbox";
import { SpriteStage } from "@/components/SpriteStage";
import { useStudio } from "@/components/StudioProvider";

export function StudioWorkspace() {
  const { state } = useStudio();

  if (state.viewMode === "sandbox") {
    return <PixelSandbox />;
  }

  return (
    <div className="grid grid-cols-1 items-start gap-5 lg:grid-cols-[380px_minmax(0,1fr)]">
      <div className="flex flex-col gap-4">
        <CharacterUploader />
        <AnimationComposer />
      </div>
      <div className="flex flex-col gap-4">
        <SpriteStage />
        <HistoryStrip />
      </div>
    </div>
  );
}
