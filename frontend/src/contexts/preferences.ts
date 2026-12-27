import { createContext, useContext } from "react";

import type { Units } from "../api/types";

export type Theme = "light" | "dark" | "system";

export type Preferences = {
  units: Units;
  setUnits: (units: Units) => void;
  theme: Theme;
  setTheme: (theme: Theme) => void;
};

export const PreferencesContext = createContext<Preferences | null>(null);

export function usePreferences(): Preferences {
  const preferences = useContext(PreferencesContext);
  if (preferences === null) throw new Error("usePreferences needs a PreferencesProvider");
  return preferences;
}
