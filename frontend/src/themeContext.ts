import { createContext, useContext } from "react";
import type { CustomColors, Mode, Role, Theme } from "./themes";

type ThemeState = {
  theme: Theme;
  mode: Mode;
  custom: CustomColors;
  error: string;
  setTheme: (id: string) => void;
  setMode: (mode: Mode) => void;
  setColor: (role: Role, value: string) => void;
  restore: () => void;
};
export const ThemeContext = createContext<ThemeState | null>(null);
export function useTheme() {
  const state = useContext(ThemeContext);
  if (!state) throw new Error("Thème manquant");
  return state;
}
