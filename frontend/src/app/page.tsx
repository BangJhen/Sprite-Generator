import { AnimationComposer } from "@/components/AnimationComposer";
import { CharacterUploader } from "@/components/CharacterUploader";
import { HistoryStrip } from "@/components/HistoryStrip";
import { SpriteStage } from "@/components/SpriteStage";
import { StudioProvider } from "@/components/StudioProvider";
import { TopBar } from "@/components/TopBar";

export default function Home() {
  return (
    <StudioProvider>
      <div className="flex min-h-screen flex-col">
        <TopBar />
        <main className="mx-auto w-full max-w-[1240px] flex-1 px-4 py-6 sm:px-6">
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
        </main>
      </div>
    </StudioProvider>
  );
}
