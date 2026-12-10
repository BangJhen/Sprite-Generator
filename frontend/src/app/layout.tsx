import type { Metadata } from "next";
import { JetBrains_Mono, Plus_Jakarta_Sans, Silkscreen } from "next/font/google";
import "./globals.css";

const jakarta = Plus_Jakarta_Sans({
  variable: "--font-jakarta",
  subsets: ["latin"],
  weight: ["400", "500", "600", "700"],
});

const jetbrains = JetBrains_Mono({
  variable: "--font-jetbrains",
  subsets: ["latin"],
  weight: ["400", "500", "600"],
});

const silkscreen = Silkscreen({
  variable: "--font-pixel",
  subsets: ["latin"],
  weight: ["400", "700"],
});

export const metadata: Metadata = {
  title: "Sprite Studio — 2D Character to Sprite Sheet",
  description:
    "Modern Pixel Atelier studio for generating consistent 8-frame 2D game sprite sheets from a single character reference.",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html
      lang="en"
      className={`${jakarta.variable} ${jetbrains.variable} ${silkscreen.variable} h-full antialiased`}
    >
      <body
        suppressHydrationWarning
        className="pixel-bg-dots min-h-full flex flex-col bg-[var(--bg-canvas)] text-[var(--ink-primary)]"
      >
        {children}
      </body>
    </html>
  );
}
