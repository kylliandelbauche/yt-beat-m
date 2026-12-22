import { contrast, luminance, mix, parseHex, readable } from "./color";

export type Mode = "light" | "dark";
/** The four colours the interface is built from; every other one is derived. */
export type Role = "background" | "panel" | "text" | "accent";
export type Colors = Record<Role, string>;
export type Theme = { id: string; name: string } & Record<Mode, Colors>;
export type CustomColors = Record<
  string,
  Partial<Record<Mode, Partial<Colors>>>
>;
export type Appearance = { theme: string; mode: Mode; colors: CustomColors };

export const ROLES: { id: Role; label: string }[] = [
  { id: "background", label: "Fond" },
  { id: "panel", label: "Panneaux" },
  { id: "text", label: "Texte" },
  { id: "accent", label: "Accent" },
];
const roleIds = ROLES.map((role) => role.id);
const colors = (
  background: string,
  panel: string,
  text: string,
  accent: string,
): Colors => ({ background, panel, text, accent });

export const THEMES: Theme[] = [
  {
    id: "sobre",
    name: "Sobre",
    light: colors("#f5f5f5", "#ffffff", "#252525", "#333333"),
    dark: colors("#171717", "#242424", "#f1f1f1", "#e5e5e5"),
  },
  {
    id: "lin",
    name: "Lin",
    light: colors("#f1ede4", "#fffef9", "#38352f", "#655d4c"),
    dark: colors("#1d1b17", "#2d2923", "#f1ede4", "#d6c8aa"),
  },
  {
    id: "sauge",
    name: "Sauge",
    light: colors("#eef1eb", "#fcfdfb", "#25382d", "#3e6650"),
    dark: colors("#141c18", "#202d25", "#e8f0e7", "#afccad"),
  },
  {
    id: "brume",
    name: "Brume",
    light: colors("#edf2f5", "#fcfdfe", "#213647", "#386880"),
    dark: colors("#141d25", "#22313d", "#e6eef4", "#a8cee1"),
  },
  {
    id: "ocean",
    name: "Océan",
    light: colors("#e3f1f6", "#f8fdff", "#0c2f40", "#00617f"),
    dark: colors("#06202b", "#0d3140", "#e0f4fa", "#4fd0e8"),
  },
  {
    id: "menthe",
    name: "Menthe",
    light: colors("#e0f5ec", "#f8fffc", "#10362a", "#00684b"),
    dark: colors("#0d1f1a", "#163029", "#e2f7ef", "#5ee6b5"),
  },
  {
    id: "olive",
    name: "Olive",
    light: colors("#efefdb", "#fdfdf3", "#30331a", "#5a6116"),
    dark: colors("#1a1c10", "#2a2d1a", "#f0f1dc", "#c6d15a"),
  },
  {
    id: "ambre",
    name: "Ambre",
    light: colors("#fbf0d9", "#fffcf4", "#3d2c0c", "#855000"),
    dark: colors("#1f170a", "#302412", "#faefd9", "#ffb938"),
  },
  {
    id: "argile",
    name: "Argile",
    light: colors("#f6e8df", "#fffaf6", "#432a1f", "#95421f"),
    dark: colors("#231813", "#36261f", "#f8e9e0", "#f5a27b"),
  },
  {
    id: "corail",
    name: "Corail",
    light: colors("#ffe9e4", "#fffaf8", "#45221d", "#ab3527"),
    dark: colors("#1c1e2b", "#2a2d3e", "#fcece8", "#ff9a89"),
  },
  {
    id: "cerise",
    name: "Cerise",
    light: colors("#f7e6e9", "#fffafb", "#3d1820", "#a01535"),
    dark: colors("#1c0e12", "#30181f", "#fae7eb", "#ff7f98"),
  },
  {
    id: "dragee",
    name: "Dragée",
    light: colors("#fde8f2", "#fffafd", "#43203a", "#a12570"),
    dark: colors("#241722", "#382435", "#fdeaf5", "#ff9fd3"),
  },
  {
    id: "prune",
    name: "Prune",
    light: colors("#f1e6f2", "#fefaff", "#371f3a", "#7a3384"),
    dark: colors("#1d1220", "#2f1e34", "#f5e8f7", "#dd9aea"),
  },
  {
    id: "lavande",
    name: "Lavande",
    light: colors("#ece8fb", "#fcfbff", "#2b2449", "#5f43b5"),
    dark: colors("#19172a", "#292541", "#edeafc", "#b7a4ff"),
  },
  {
    id: "indigo",
    name: "Indigo",
    light: colors("#e4e9fb", "#fafbff", "#18244d", "#2f49b8"),
    dark: colors("#0d1330", "#182148", "#e5eafe", "#8fa8ff"),
  },
  {
    id: "neon",
    name: "Néon",
    light: colors("#ecece9", "#ffffff", "#15151c", "#416300"),
    dark: colors("#0b0b10", "#1a1a23", "#f2f2f7", "#b8ff3c"),
  },
];
export const DEFAULT_APPEARANCE: Appearance = {
  theme: "sobre",
  mode: "light",
  colors: {},
};

export type Tokens = Record<string, string>;
const paper = (
  sidebar: string,
  surface: string,
  muted: string,
  rule: string,
  edge: string,
  selected: string,
  hover: string,
  highlight: string,
  shadow: string,
  floating: string,
  onaccent: string,
  coverScrim: string,
): Tokens => ({
  "--sidebar": sidebar,
  "--surface": surface,
  "--muted": muted,
  "--rule": rule,
  "--edge": edge,
  "--selected": selected,
  "--hover": hover,
  "--highlight": highlight,
  "--shadow": shadow,
  "--floating": floating,
  "--onaccent": onaccent,
  "--cover-scrim": coverScrim,
});
// Exact values of the Paper themes (#78). They must not change.
// prettier-ignore
const PAPER: Record<string, Record<Mode, Tokens>> = {
  sobre: {
    light: paper("#fafafaf0", "#fffffff2", "#686868", "#dedede", "#a5a5a5", "#e5e5e5", "#efefef", "#ffffffd9", "#00000014", "#ffffff", "#ffffff", "#242424de"),
    dark: paper("#1e1e1ef2", "#242424f2", "#b3b3b3", "#424242", "#808080", "#353535", "#333333", "#ffffff1c", "#00000066", "#3b3b3b", "#202020", "#202020e6"),
  },
  lin: {
    light: paper("#faf8f1ef", "#fffef9f0", "#716b60", "#ddd7cb", "#a69d8a", "#e5dccb", "#ece5d9", "#ffffffde", "#5e533921", "#fffef9", "#ffffff", "#302d29de"),
    dark: paper("#24211cf2", "#2d2923f2", "#c4bcad", "#4b453b", "#928775", "#494033", "#3d362d", "#c6b69826", "#00000052", "#343028", "#292419", "#241f19de"),
  },
  sauge: {
    light: paper("#f9fbf7e6", "#fcfdfbef", "#596d60", "#d2dcd1", "#819682", "#dde8d9", "#e5ede1", "#ffffffdd", "#344e3629", "#ffffff", "#ffffff", "#16191fd9"),
    dark: paper("#1a251fe6", "#202d25ee", "#b0c2b2", "#3b4e40", "#7a9580", "#344d3a", "#2d4032", "#8fab9533", "#0000005c", "#2d3d32", "#19251b", "#16191fd9"),
  },
  brume: {
    light: paper("#f8fbfde6", "#fcfdfeef", "#526c7c", "#ccdbe3", "#7f9aae", "#d9e8ef", "#e2edf3", "#ffffffe6", "#2b4f6d2b", "#ffffff", "#ffffff", "#16191fd9"),
    dark: paper("#1b2832e6", "#22313dee", "#adc0ce", "#3a5061", "#7e9bad", "#304d60", "#2d4252", "#92b2c833", "#00000066", "#304454", "#182b36", "#16191fd9"),
  },
};

/** A dark background needs the dark treatment, whatever mode it was set in. */
export function isDark(c: Colors) {
  return luminance(c.background) < 0.18;
}
function derive(c: Colors): Tokens {
  const dark = isDark(c);
  // On dark themes both states must stand out from the lighter floating panels.
  const selected = dark
    ? mix(c.panel, c.accent, 0.18)
    : mix(c.background, c.accent, 0.12);
  const hover = dark
    ? mix(c.panel, c.accent, 0.12)
    : mix(c.background, c.accent, 0.07);
  const floating = dark ? mix(c.panel, c.text, 0.03) : c.panel;
  const surfaces = [c.background, c.panel, selected, hover, floating];
  const darkInk = mix("#000000", c.accent, 0.12);
  return {
    "--bg": c.background,
    "--ink": c.text,
    "--accent": c.accent,
    "--sidebar": `${mix(c.background, c.panel, dark ? 0.4 : 0.7)}f0`,
    "--surface": `${c.panel}f0`,
    "--floating": floating,
    "--selected": selected,
    "--hover": hover,
    "--muted": readable(mix(c.text, c.background, 0.3), c.text, surfaces, 4.5),
    "--rule": mix(c.panel, c.text, dark ? 0.18 : 0.15),
    // Also the focus outline, hence the 3:1 minimum for interface marks.
    "--edge": readable(mix(c.panel, c.text, 0.45), c.text, surfaces, 3),
    "--highlight": dark ? `${c.accent}26` : "#ffffffdd",
    "--shadow": dark ? "#00000066" : `${c.text}26`,
    "--onaccent":
      contrast("#ffffff", c.accent) >= contrast(darkInk, c.accent)
        ? "#ffffff"
        : darkInk,
    "--cover-scrim": "#16191fd9",
    "--cover-ink": "#ffffff",
    "--error": dark
      ? readable("#f3b2ac", "#ffffff", surfaces, 4.5)
      : readable("#b73b3b", "#000000", surfaces, 4.5),
  };
}
export function findTheme(id: string) {
  return THEMES.find((theme) => theme.id === id) ?? THEMES[0];
}
export function resolveColors(
  theme: Theme,
  mode: Mode,
  custom: CustomColors,
): Colors {
  return { ...theme[mode], ...custom[theme.id]?.[mode] };
}
/** CSS variables of a theme. On a Paper theme, only what an edit affects moves. */
export function tokens(theme: Theme, mode: Mode, custom: CustomColors): Tokens {
  const result = derive(resolveColors(theme, mode, custom));
  const native = PAPER[theme.id]?.[mode];
  if (!native) return result;
  const untouched = derive(theme[mode]);
  for (const [name, value] of Object.entries(native))
    if (result[name] === untouched[name]) result[name] = value;
  if (result["--error"] === untouched["--error"])
    result["--error"] = mode === "dark" ? "#f3b2ac" : "#b73b3b";
  return result;
}
export function isCustomized(custom: CustomColors, id: string, mode: Mode) {
  return Object.keys(custom[id]?.[mode] ?? {}).length > 0;
}
/** Store one edit; a colour set back to its original is no longer an edit. */
export function withColor(
  custom: CustomColors,
  theme: Theme,
  mode: Mode,
  role: Role,
  value: string,
): CustomColors {
  const edits = { ...custom[theme.id]?.[mode], [role]: value };
  if (value === theme[mode][role]) delete edits[role];
  return { ...custom, [theme.id]: { ...custom[theme.id], [mode]: edits } };
}
export function withoutEdits(
  custom: CustomColors,
  id: string,
  mode: Mode,
): CustomColors {
  return { ...custom, [id]: { ...custom[id], [mode]: {} } };
}
export const MINIMUM_CONTRAST = 4.5;
/** Least readable pair under the WCAG minimum for running text, if any. */
export function contrastIssue(c: Colors) {
  const pairs = (["text", "accent"] as const).flatMap((front) =>
    (["background", "panel"] as const).map((back) => ({
      front,
      back,
      ratio: contrast(c[front], c[back]),
    })),
  );
  const worst = pairs.reduce((a, b) => (b.ratio < a.ratio ? b : a));
  return worst.ratio < MINIMUM_CONTRAST ? worst : null;
}
/** Read stored preferences without trusting their content. */
export function readAppearance(value: unknown): Appearance | null {
  if (!value || typeof value !== "object") return null;
  const saved = value as Record<string, unknown>;
  const custom: CustomColors = {};
  for (const theme of THEMES)
    for (const mode of ["light", "dark"] as const) {
      const edits = (saved.colors as CustomColors | undefined)?.[theme.id]?.[
        mode
      ];
      for (const role of roleIds) {
        const color = edits?.[role];
        const hex = typeof color === "string" ? parseHex(color) : null;
        if (hex)
          Object.assign(custom, withColor(custom, theme, mode, role, hex));
      }
    }
  return {
    theme: findTheme(String(saved.theme)).id,
    mode: saved.mode === "dark" ? "dark" : "light",
    colors: custom,
  };
}
