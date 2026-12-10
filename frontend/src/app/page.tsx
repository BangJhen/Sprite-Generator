import { StudioProvider } from "@/components/StudioProvider";
import { StudioWorkspace } from "@/components/StudioWorkspace";
import { TopBar } from "@/components/TopBar";

export default function Home() {
  return (
    <StudioProvider>
      <div className="flex min-h-screen flex-col">
        <TopBar />
        <main className="mx-auto w-full max-w-[1240px] flex-1 px-4 py-6 sm:px-6">
          <StudioWorkspace />
        </main>
      </div>
    </StudioProvider>
  );
}
