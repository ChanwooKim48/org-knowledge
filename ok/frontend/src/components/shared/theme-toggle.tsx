"use client";

import { useTheme } from "next-themes";
import { useEffect } from "react";
import { Sun, Moon, Monitor } from "lucide-react";
import { Button } from "@/components/ui/button";
import { useThemeStore } from "@/lib/stores/theme-store";

const themeOrder = ["system", "light", "dark"] as const;
const themeIcons = {
  system: Monitor,
  light: Sun,
  dark: Moon,
} as const;
const themeLabels = {
  system: "System theme",
  light: "Light theme",
  dark: "Dark theme",
} as const;

export function ThemeToggle() {
  const { theme: resolvedTheme, setTheme: setNextTheme } = useTheme();
  const { theme, setTheme: setStoreTheme } = useThemeStore();

  // Sync store with next-themes on mount
  useEffect(() => {
    if (resolvedTheme) {
      const validTheme = themeOrder.includes(resolvedTheme as (typeof themeOrder)[number])
        ? (resolvedTheme as (typeof themeOrder)[number])
        : "system";
      setStoreTheme(validTheme);
    }
  }, [resolvedTheme, setStoreTheme]);

  function cycleTheme() {
    const currentIndex = themeOrder.indexOf(theme);
    const nextIndex = (currentIndex + 1) % themeOrder.length;
    const nextTheme = themeOrder[nextIndex];
    setNextTheme(nextTheme);
    setStoreTheme(nextTheme);
  }

  const Icon = themeIcons[theme];

  return (
    <Button
      variant="ghost"
      size="icon"
      onClick={cycleTheme}
      aria-label={themeLabels[theme]}
      className="text-sidebar-foreground hover:bg-sidebar-accent"
    >
      <Icon className="size-4" />
    </Button>
  );
}
