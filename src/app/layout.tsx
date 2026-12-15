import type { Metadata } from "next";
import Link from "next/link";
import { Geist, Geist_Mono } from "next/font/google";
import { MockBadge } from "@/components/Badge";
import { Nav } from "@/components/Nav";
import { isMockData } from "@/lib/data";
import "./globals.css";

const geistSans = Geist({
  variable: "--font-geist-sans",
  subsets: ["latin"],
});

const geistMono = Geist_Mono({
  variable: "--font-geist-mono",
  subsets: ["latin"],
});

export const metadata: Metadata = {
  title: "Fantasy Football Hall of Fame",
  description: "Champions, brackets, records and all-time standings for the league.",
};

export default function RootLayout({ children }: LayoutProps<"/">) {
  const mock = isMockData();
  return (
    <html
      lang="en"
      className={`${geistSans.variable} ${geistMono.variable} h-full antialiased`}
    >
      <body className="flex min-h-full flex-col bg-slate-950 pb-14 text-slate-200 sm:pb-0">
        <a
          href="#main"
          className="sr-only focus:not-sr-only focus:absolute focus:left-2 focus:top-2 focus:z-50 focus:rounded focus:bg-amber-400 focus:px-3 focus:py-2 focus:text-slate-950"
        >
          Skip to content
        </a>
        <header className="border-b border-slate-800 bg-slate-900">
          <div className="mx-auto flex w-full max-w-6xl flex-col gap-2 px-4 py-3 sm:flex-row sm:flex-wrap sm:items-center sm:justify-between">
            <div className="flex items-center gap-3">
              <span className="text-lg font-bold text-amber-400">🏆 Hall of Fame</span>
              {mock ? <MockBadge /> : null}
            </div>
            <Nav />
          </div>
        </header>
        <main id="main" className="mx-auto w-full max-w-6xl flex-1 px-4 py-6 sm:py-8">
          {children}
        </main>
        <footer className="border-t border-slate-800 px-4 py-4 text-center text-sm text-slate-400">
          Fantasy Football League Hall of Fame{mock ? " · sample data" : ""}
          {" · "}
          <Link href="/constitution" className="inline-flex min-h-11 items-center underline hover:text-slate-100">
            League Constitution
          </Link>
          {" · "}
          <Link href="/commissioner" className="inline-flex min-h-11 items-center underline hover:text-slate-100">
            Commissioner
          </Link>
        </footer>
      </body>
    </html>
  );
}
