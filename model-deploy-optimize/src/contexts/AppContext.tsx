import { createContext, useContext, useState, type ReactNode } from "react";
import type { Locale, TranslationKey } from "@/lib/i18n";
import { translations } from "@/lib/i18n";

export type ColorTheme = "cyan" | "blue" | "green" | "orange" | "purple";

interface AppContextType {
  locale: Locale;
  setLocale: (l: Locale) => void;
  t: (key: TranslationKey) => string;
  colorTheme: ColorTheme;
  setColorTheme: (theme: ColorTheme) => void;
}

const AppContext = createContext<AppContextType | null>(null);

const themeVars: Record<ColorTheme, Record<string, string>> = {
  cyan: {
    "--primary": "174 72% 50%",
    "--accent": "174 60% 40%",
    "--ring": "174 72% 50%",
    "--sidebar-primary": "174 72% 50%",
    "--sidebar-ring": "174 72% 50%",
    "--chart-cyan": "174 72% 50%",
  },
  blue: {
    "--primary": "217 91% 60%",
    "--accent": "217 80% 50%",
    "--ring": "217 91% 60%",
    "--sidebar-primary": "217 91% 60%",
    "--sidebar-ring": "217 91% 60%",
    "--chart-cyan": "217 91% 60%",
  },
  green: {
    "--primary": "152 60% 45%",
    "--accent": "152 50% 38%",
    "--ring": "152 60% 45%",
    "--sidebar-primary": "152 60% 45%",
    "--sidebar-ring": "152 60% 45%",
    "--chart-cyan": "152 60% 45%",
  },
  orange: {
    "--primary": "28 90% 55%",
    "--accent": "28 80% 45%",
    "--ring": "28 90% 55%",
    "--sidebar-primary": "28 90% 55%",
    "--sidebar-ring": "28 90% 55%",
    "--chart-cyan": "28 90% 55%",
  },
  purple: {
    "--primary": "270 60% 60%",
    "--accent": "270 50% 50%",
    "--ring": "270 60% 60%",
    "--sidebar-primary": "270 60% 60%",
    "--sidebar-ring": "270 60% 60%",
    "--chart-cyan": "270 60% 60%",
  },
};

function applyTheme(theme: ColorTheme) {
  const root = document.documentElement;
  const vars = themeVars[theme];
  Object.entries(vars).forEach(([key, value]) => {
    root.style.setProperty(key, value);
  });
}

export function AppProvider({ children }: { children: ReactNode }) {
  const [locale, setLocale] = useState<Locale>("zh");
  const [colorTheme, setColorThemeState] = useState<ColorTheme>("cyan");

  const t = (key: TranslationKey): string => {
    return translations[key]?.[locale] || key;
  };

  const setColorTheme = (theme: ColorTheme) => {
    setColorThemeState(theme);
    applyTheme(theme);
  };

  return (
    <AppContext.Provider value={{ locale, setLocale, t, colorTheme, setColorTheme }}>
      {children}
    </AppContext.Provider>
  );
}

export function useApp() {
  const ctx = useContext(AppContext);
  if (!ctx) throw new Error("useApp must be used within AppProvider");
  return ctx;
}
