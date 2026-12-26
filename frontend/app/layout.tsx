
import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "AURA — Your Intelligent AI Workspace",
  description:
    "AURA is your personal AI workspace for conversations, productivity, email and calendar workflows.",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}
