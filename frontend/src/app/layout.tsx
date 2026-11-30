import type { Metadata, Viewport } from "next";
import "./globals.css";
export const metadata: Metadata = { title: "VITALIS · Health intelligence", description: "Local synthetic wellness analytics for development review." };
export const viewport: Viewport = { width: "device-width", initialScale: 1, viewportFit: "cover" };
export default function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  return <html lang="uk"><body>{children}</body></html>;
}
