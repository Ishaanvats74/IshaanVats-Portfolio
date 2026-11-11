import type { Metadata } from "next";
import { Providers } from "@/components/providers";
import { Shell } from "@/components/shell";
import "./globals.css";

export const metadata: Metadata = { title: { default: "PropTrust — Evidence before decisions", template: "%s · PropTrust" }, description: "Inspector-led property evidence, independent agent research, and resident experiences. Understand the home beyond the listing." };

export default function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  return <html lang="en" suppressHydrationWarning><body><a href="#main-content" className="skip-link">Skip to content</a><Providers><Shell>{children}</Shell></Providers></body></html>;
}
