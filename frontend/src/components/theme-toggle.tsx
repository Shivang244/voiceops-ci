"use client";

import { useEffect, useState } from "react";
import { Moon, Sun } from "lucide-react";

type Scheme = "light" | "dark";

function resolveSystemScheme(): Scheme {
  if (typeof window === "undefined") return "light";
  return window.matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light";
}

function applyScheme(stored: Scheme | null) {
  const meta = document.querySelector<HTMLMetaElement>('meta[name="color-scheme"]');
  if (meta) {
    meta.content = stored ?? "light dark";
  }
  const effective = stored ?? resolveSystemScheme();
  document.documentElement.classList.toggle("dark", effective === "dark");
}

export function ThemeToggle() {
  const [effective, setEffective] = useState<Scheme>("light");

  useEffect(() => {
    const readAndSync = () => {
      let stored: Scheme | null = null;
      try {
        const val = localStorage.getItem("color-scheme");
        if (val === "light" || val === "dark") stored = val;
      } catch {
        // Ignore storage restrictions
      }
      applyScheme(stored);
      setEffective(stored ?? resolveSystemScheme());
    };

    readAndSync();
    const mq = window.matchMedia("(prefers-color-scheme: dark)");
    const onSystemChange = () => readAndSync();
    const onStorage = (e: StorageEvent) => {
      if (e.key === "color-scheme") readAndSync();
    };
    mq.addEventListener("change", onSystemChange);
    window.addEventListener("storage", onStorage);
    return () => {
      mq.removeEventListener("change", onSystemChange);
      window.removeEventListener("storage", onStorage);
    };
  }, []);

  const toggle = () => {
    const system = resolveSystemScheme();
    const target: Scheme = effective === "dark" ? "light" : "dark";
    const nextStored: Scheme | null = target === system ? null : target;
    try {
      if (nextStored) {
        localStorage.setItem("color-scheme", nextStored);
      } else {
        localStorage.removeItem("color-scheme");
      }
    } catch {
      // Still apply in-memory even if storage is blocked
    }
    applyScheme(nextStored);
    setEffective(target);
  };

  return (
    <button
      type="button"
      onClick={toggle}
      aria-label={effective === "dark" ? "Switch to light theme" : "Switch to dark theme"}
      className="inline-flex h-8 w-full items-center justify-between rounded-lg border border-border bg-secondary/50 px-2.5 text-xs font-medium text-muted-foreground transition-colors hover:bg-accent hover:text-foreground"
    >
      <span>{effective === "dark" ? "Dark mode" : "Light mode"}</span>
      {effective === "dark" ? <Moon className="h-3.5 w-3.5" /> : <Sun className="h-3.5 w-3.5" />}
    </button>
  );
}
