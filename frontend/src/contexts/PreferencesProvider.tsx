import { useEffect, useMemo, useState, type ReactNode } from "react";

import type { Units } from "../api/types";
import { PreferencesContext, type Theme } from "./preferences";

const UNITS: readonly Units[] = ["metric", "imperial"];
const THEMES: readonly Theme[] = ["light", "dark", "system"];

/** Units and theme, remembered in this browser. */
export function PreferencesProvider({ children }: { children: ReactNode }) {
  const [units, setUnits] = useSaved("atmos.units", UNITS, "metric");
  const [theme, setTheme] = useSaved("atmos.theme", THEMES, "system");

  useEffect(() => {
    const system = window.matchMedia("(prefers-color-scheme: dark)");
    const apply = () => {
      const isDark = theme === "dark" || (theme === "system" && system.matches);
      document.documentElement.classList.toggle("dark", isDark);
    };
    apply();
    system.addEventListener("change", apply);
    return () => system.removeEventListener("change", apply);
  }, [theme]);

  const preferences = useMemo(
    () => ({ units, setUnits, theme, setTheme }),
    [units, setUnits, theme, setTheme],
  );
  return <PreferencesContext value={preferences}>{children}</PreferencesContext>;
}

function useSaved<Value extends string>(key: string, allowed: readonly Value[], fallback: Value) {
  const [value, setValue] = useState<Value>(() => {
    try {
      const saved = localStorage.getItem(key);
      return allowed.find((option) => option === saved) ?? fallback;
    } catch {
      return fallback;
    }
  });

  useEffect(() => {
    try {
      localStorage.setItem(key, value);
    } catch {
      // Storage is blocked. The choice lasts until the page is closed.
    }
  }, [key, value]);

  return [value, setValue] as const;
}
