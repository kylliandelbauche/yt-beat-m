import { api } from "./api";
import { DEFAULT_APPEARANCE, readAppearance } from "./themes";
import type { Appearance } from "./themes";

/** Choice made before themes were stored by the engine (#147). */
function browserChoice() {
  try {
    const theme = localStorage.getItem("beat-m-palette");
    return theme
      ? readAppearance({ theme, mode: localStorage.getItem("beat-m-mode") })
      : null;
  } catch {
    return null;
  }
}
/** Read before the first render so the window never opens in another theme. */
export async function loadAppearance(): Promise<Appearance> {
  try {
    const saved = await api<{ appearance: unknown }>("/api/appearance", {
      signal: AbortSignal.timeout(1500),
    });
    const appearance = readAppearance(saved.appearance);
    if (appearance) return appearance;
  } catch {
    /* The interface stays usable without the engine. */
  }
  return browserChoice() ?? DEFAULT_APPEARANCE;
}
export function saveAppearance(value: Appearance) {
  return api<unknown>("/api/appearance", {
    method: "PUT",
    body: JSON.stringify(value),
  });
}
