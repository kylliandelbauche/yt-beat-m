import { useEffect, useLayoutEffect, useRef, useState } from "react";
import type { ReactNode } from "react";
import { saveAppearance } from "./appearance";
import { ThemeContext } from "./themeContext";
import {
  findTheme,
  isDark,
  resolveColors,
  tokens,
  withColor,
  withoutEdits,
} from "./themes";
import type { Appearance } from "./themes";

export function ThemeProvider({
  initial,
  children,
}: {
  initial: Appearance;
  children: ReactNode;
}) {
  const [appearance, setAppearance] = useState(initial);
  const [error, setError] = useState("");
  const saved = useRef(initial),
    latest = useRef(initial),
    writing = useRef(false);
  const { mode, colors } = appearance,
    theme = findTheme(appearance.theme);

  useLayoutEffect(() => {
    const root = document.documentElement;
    root.dataset.palette = theme.id;
    root.dataset.mode = mode;
    root.style.colorScheme = isDark(resolveColors(theme, mode, colors))
      ? "dark"
      : "light";
    for (const [name, value] of Object.entries(tokens(theme, mode, colors)))
      root.style.setProperty(name, value);
  }, [theme, mode, colors]);

  // One write at a time, always of the latest choice: a drag in the picker
  // skips its intermediate colours and an older choice never lands last.
  useEffect(() => {
    latest.current = appearance;
    if (writing.current) return;
    writing.current = true;
    void (async () => {
      while (saved.current !== latest.current) {
        const next = latest.current;
        try {
          await saveAppearance(next);
          setError("");
        } catch {
          setError("Thème non enregistré : le moteur local ne répond pas.");
        }
        saved.current = next;
      }
      writing.current = false;
    })();
  }, [appearance]);

  return (
    <ThemeContext
      value={{
        theme,
        mode,
        custom: colors,
        error,
        setTheme: (id) => setAppearance((a) => ({ ...a, theme: id })),
        setMode: (value) => setAppearance((a) => ({ ...a, mode: value })),
        setColor: (role, value) =>
          setAppearance((a) => ({
            ...a,
            colors: withColor(a.colors, findTheme(a.theme), a.mode, role, value),
          })),
        restore: () =>
          setAppearance((a) => ({
            ...a,
            colors: withoutEdits(a.colors, a.theme, a.mode),
          })),
      }}
    >
      {children}
    </ThemeContext>
  );
}
