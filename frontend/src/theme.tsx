import { useEffect, useState } from "react";
import { Moon, Sun } from "lucide-react";

const KEY = "caterpro.theme";

export function readDark() {
  try {
    return localStorage.getItem(KEY) === "dark";
  } catch {
    return false;
  }
}

export function applyDark(dark: boolean) {
  document.documentElement.classList.toggle("dark", dark);
  try {
    localStorage.setItem(KEY, dark ? "dark" : "light");
  } catch {
    /* private mode can block storage */
  }
  window.dispatchEvent(new Event("caterpro-theme"));
}

export function useDark() {
  const [dark, setDark] = useState(readDark);
  useEffect(() => {
    const sync = () => setDark(readDark());
    window.addEventListener("caterpro-theme", sync);
    window.addEventListener("storage", sync);
    return () => {
      window.removeEventListener("caterpro-theme", sync);
      window.removeEventListener("storage", sync);
    };
  }, []);
  return dark;
}

export function ThemeToggle() {
  const dark = useDark();
  return (
    <button
      type="button"
      className="inline-flex h-9 shrink-0 items-center gap-1.5 rounded-full border border-line bg-card px-3 text-xs font-semibold text-ink"
      aria-pressed={dark}
      aria-label={dark ? "Turn off dark mode" : "Turn on dark mode"}
      onClick={() => applyDark(!dark)}
    >
      {dark ? <Moon className="h-3.5 w-3.5" aria-hidden="true" /> : <Sun className="h-3.5 w-3.5" aria-hidden="true" />}
      Dark
    </button>
  );
}
