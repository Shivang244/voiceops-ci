"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useEffect, useState } from "react";
import {
  Activity,
  AudioWaveform,
  FileCode2,
  GitCompareArrows,
  LayoutDashboard,
  ListChecks,
  Menu,
  X,
} from "lucide-react";
import { api } from "@/lib/api";
import type { HealthResponse } from "@/lib/types";
import { cn } from "@/lib/utils";
import { ThemeToggle } from "./theme-toggle";

const NAV_ITEMS = [
  { href: "/", label: "Overview", icon: LayoutDashboard },
  { href: "/suites", label: "Test Suites", icon: ListChecks },
  { href: "/compare", label: "Compare Runs", icon: GitCompareArrows },
  { href: "/scenarios", label: "Scenario Editor", icon: FileCode2 },
];

export function AppShell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const [mobileOpen, setMobileOpen] = useState(false);
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [offline, setOffline] = useState(false);

  useEffect(() => {
    api
      .health()
      .then((h) => {
        setHealth(h);
        setOffline(false);
      })
      .catch(() => setOffline(true));
  }, []);

  const isActive = (href: string) => {
    if (href === "/") return pathname === "/";
    return pathname.startsWith(href);
  };

  const sidebarContent = (
    <div className="flex h-full flex-col justify-between p-4">
      <div>
        <Link
          href="/"
          className="mb-6 flex items-center gap-2.5 rounded-lg px-2 py-1.5"
          onClick={() => setMobileOpen(false)}
        >
          <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-foreground text-background shadow-sm">
            <AudioWaveform className="h-4 w-4" />
          </div>
          <div className="flex flex-col leading-tight">
            <span className="text-sm font-semibold tracking-tight">VoiceOps CI</span>
            <span className="text-[11px] text-muted-foreground">Agent Evaluation Lab</span>
          </div>
        </Link>

        <nav className="space-y-1" aria-label="Main navigation">
          {NAV_ITEMS.map((item) => {
            const Icon = item.icon;
            const active = isActive(item.href);
            return (
              <Link
                key={item.href}
                href={item.href}
                onClick={() => setMobileOpen(false)}
                className={cn(
                  "flex items-center gap-2.5 rounded-lg px-3 py-2 text-sm font-medium transition-colors",
                  active
                    ? "bg-secondary text-foreground shadow-sm"
                    : "text-muted-foreground hover:bg-secondary/60 hover:text-foreground"
                )}
              >
                <Icon className="h-4 w-4 shrink-0" />
                {item.label}
              </Link>
            );
          })}
        </nav>
      </div>

      <div className="space-y-3 border-t border-border pt-4">
        <div className="rounded-lg border border-border bg-secondary/40 p-2.5 text-[11px]">
          <div className="flex items-center gap-1.5 font-medium text-foreground">
            <Activity
              className={cn(
                "h-3.5 w-3.5",
                offline
                  ? "text-rose-500"
                  : health?.elevenlabs_configured
                    ? "text-violet-500"
                    : "text-emerald-500"
              )}
            />
            {offline
              ? "API offline"
              : health?.elevenlabs_configured
                ? "ElevenLabs Live Ready"
                : "Mock Provider Active"}
          </div>
          <p className="mt-1 text-muted-foreground">
            {offline
              ? "Start FastAPI on :8000"
              : health?.elevenlabs_configured
                ? "Mock + Live ElevenLabs enabled"
                : "Set ELEVENLABS_* env vars for live runs"}
          </p>
        </div>
        <ThemeToggle />
      </div>
    </div>
  );

  return (
    <div className="min-h-screen bg-background">
      {/* Desktop sidebar */}
      <aside className="fixed inset-y-0 left-0 z-30 hidden w-60 border-r border-border bg-card lg:block">
        {sidebarContent}
      </aside>

      {/* Mobile header */}
      <header className="sticky top-0 z-20 flex h-14 items-center justify-between border-b border-border bg-card/95 px-4 backdrop-blur lg:hidden">
        <Link href="/" className="flex items-center gap-2">
          <div className="flex h-7 w-7 items-center justify-center rounded-md bg-foreground text-background">
            <AudioWaveform className="h-3.5 w-3.5" />
          </div>
          <span className="text-sm font-semibold">VoiceOps CI</span>
        </Link>
        <button
          type="button"
          onClick={() => setMobileOpen((v) => !v)}
          className="rounded-md p-1.5 text-muted-foreground hover:bg-accent hover:text-foreground"
          aria-label="Toggle navigation menu"
        >
          {mobileOpen ? <X className="h-5 w-5" /> : <Menu className="h-5 w-5" />}
        </button>
      </header>

      {/* Mobile drawer */}
      {mobileOpen && (
        <div className="fixed inset-0 z-40 flex lg:hidden">
          <div
            className="fixed inset-0 bg-black/50"
            onClick={() => setMobileOpen(false)}
            aria-hidden="true"
          />
          <aside className="relative z-50 w-64 border-r border-border bg-card shadow-xl">
            {sidebarContent}
          </aside>
        </div>
      )}

      <main className="lg:pl-60">
        <div className="mx-auto max-w-7xl px-4 py-6 sm:px-6 lg:px-8">{children}</div>
      </main>
    </div>
  );
}
