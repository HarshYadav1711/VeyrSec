import type { Metadata } from "next";
import type { ReactNode } from "react";
import { connection } from "next/server";
import { GeistMono } from "geist/font/mono";
import { GeistSans } from "geist/font/sans";
import "./globals.css";

export const metadata: Metadata = {
  title: { default: "VeyrSec — simulated security analyst assessment", template: "%s · VeyrSec" },
  description: "Interactive cybersecurity and compliance skills assessment (simulated exercise).",
};

export default async function RootLayout({ children }: { children: ReactNode }) {
  await connection(); // dynamic rendering: the per-request CSP nonce in proxy.ts must reach the framework scripts
  return (
    <html lang="en" className={`${GeistSans.variable} ${GeistMono.variable}`}>
      <body>
        <a href="#main" className="sr-only focus:not-sr-only focus:fixed focus:left-3 focus:top-3 focus:z-50 focus:rounded-control focus:bg-surface focus:px-3 focus:py-2">Skip to main content</a>
        {children}
      </body>
    </html>
  );
}
