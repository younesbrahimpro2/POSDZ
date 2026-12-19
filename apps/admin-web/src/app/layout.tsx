import type { Metadata, Viewport } from "next";
import "./globals.css";
import { AuthProvider } from "@/features/auth/auth-provider";

export const metadata: Metadata = {
  title: { default: "POSDZ | Smart Retail DZ", template: "%s | POSDZ" },
  description: "نظام نقاط بيع وإدارة تجارية مصمم لتجار الجزائر.",
  applicationName: "POSDZ",
  robots: { index: false, follow: false },
};

export const viewport: Viewport = {
  width: "device-width",
  initialScale: 1,
  themeColor: "#174E43",
};

export default function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  return (
    <html lang="ar" dir="rtl">
      <body><AuthProvider>{children}</AuthProvider></body>
    </html>
  );
}
