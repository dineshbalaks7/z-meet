import { createContext, useContext, useEffect, useState } from "react";
import type { PropsWithChildren } from "react";

export type Theme = "light" | "dark" | "system";

const ThemeContext = createContext<{
  theme: Theme;
  resolvedTheme: "light" | "dark";
  setTheme: (theme: Theme) => void;
} | null>(null);

const THEME_KEY = "z-meet-theme";
const THEME_VERSION_KEY = "z-meet-theme-version";
const CURRENT_THEME_VERSION = "white-glass-v1";

function initialTheme(): Theme {
  try {
    if (localStorage.getItem(THEME_VERSION_KEY) !== CURRENT_THEME_VERSION) {
      localStorage.setItem(THEME_VERSION_KEY, CURRENT_THEME_VERSION);
      localStorage.setItem(THEME_KEY, "light");
      return "light";
    }
    const stored = localStorage.getItem(THEME_KEY);
    return stored === "light" || stored === "dark" || stored === "system"
      ? stored
      : "light";
  } catch {
    return "light";
  }
}

function getSystemDark(): boolean {
  if (typeof window === "undefined" || typeof window.matchMedia !== "function") {
    return false;
  }
  return window.matchMedia("(prefers-color-scheme: dark)").matches;
}

export function ThemeProvider({ children }: PropsWithChildren) {
  const [theme, setTheme] = useState<Theme>(initialTheme);
  const [systemDark, setSystemDark] = useState<boolean>(getSystemDark);
  const resolvedTheme =
    theme === "system" ? (systemDark ? "dark" : "light") : theme;

  useEffect(() => {
    if (typeof window === "undefined" || typeof window.matchMedia !== "function") {
      return;
    }
    const media = window.matchMedia("(prefers-color-scheme: dark)");
    const syncSystemTheme = () => setSystemDark(media.matches);
    syncSystemTheme();
    media.addEventListener("change", syncSystemTheme);
    return () => media.removeEventListener("change", syncSystemTheme);
  }, []);

  useEffect(() => {
    document.documentElement.classList.toggle("dark", resolvedTheme === "dark");
    document.documentElement.style.colorScheme = resolvedTheme;
    const themeColorMeta = document.querySelector<HTMLMetaElement>(
      'meta[name="theme-color"]:not([media])'
    );
    const activeColor = resolvedTheme === "dark" ? "#0B0B0D" : "#FFFFFF";
    if (theme === "system") {
      themeColorMeta?.remove();
    } else if (themeColorMeta) {
      themeColorMeta.content = activeColor;
    } else {
      const meta = document.createElement("meta");
      meta.name = "theme-color";
      meta.content = activeColor;
      document.head.appendChild(meta);
    }
    try {
      localStorage.setItem("z-meet-theme", theme);
    } catch {
      // The theme still works when browser storage is unavailable.
    }
  }, [theme, resolvedTheme]);

  return (
    <ThemeContext.Provider value={{ theme, resolvedTheme, setTheme }}>
      {children}
    </ThemeContext.Provider>
  );
}

export function useTheme() {
  const context = useContext(ThemeContext);
  if (!context) throw new Error("useTheme must be used within ThemeProvider");
  return context;
}
