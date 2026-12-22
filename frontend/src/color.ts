// Colour arithmetic shared by the themes and the picker. Every colour is "#rrggbb".
export type Hsv = { h: number; s: number; v: number };

export function parseHex(value: string): string | null {
  const text = value.trim().replace(/^#/, "").toLowerCase();
  if (/^[0-9a-f]{6}$/.test(text)) return `#${text}`;
  if (/^[0-9a-f]{3}$/.test(text)) return `#${text.replace(/./g, "$&$&")}`;
  return null;
}
function channels(hex: string) {
  return [1, 3, 5].map((start) => parseInt(hex.slice(start, start + 2), 16));
}
function toHex(values: number[]) {
  return `#${values.map((n) => Math.round(n).toString(16).padStart(2, "0")).join("")}`;
}
/** Move `amount` (0 to 1) of the way from one colour to another. */
export function mix(from: string, to: string, amount: number) {
  const target = channels(to);
  return toHex(channels(from).map((n, i) => n + (target[i] - n) * amount));
}
/** WCAG 2 relative luminance. */
export function luminance(hex: string) {
  const [r, g, b] = channels(hex).map((n) => {
    const c = n / 255;
    return c <= 0.04045 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4;
  });
  return 0.2126 * r + 0.7152 * g + 0.0722 * b;
}
/** WCAG 2 contrast ratio, from 1 to 21. */
export function contrast(a: string, b: string) {
  const [low, high] = [luminance(a), luminance(b)].sort((x, y) => x - y);
  return (high + 0.05) / (low + 0.05);
}
/** First step from `color` towards `target` that reads on every background. */
export function readable(
  color: string,
  target: string,
  backgrounds: string[],
  minimum: number,
) {
  for (let step = 0; step < 20; step++) {
    const candidate = mix(color, target, step / 20);
    if (backgrounds.every((bg) => contrast(candidate, bg) >= minimum))
      return candidate;
  }
  return target;
}
export function toHsv(hex: string): Hsv {
  const [r, g, b] = channels(hex).map((n) => n / 255);
  const v = Math.max(r, g, b),
    range = v - Math.min(r, g, b);
  const sector = !range
    ? 0
    : v === r
      ? ((g - b) / range + 6) % 6
      : v === g
        ? (b - r) / range + 2
        : (r - g) / range + 4;
  return { h: sector * 60, s: v ? range / v : 0, v };
}
export function fromHsv({ h, s, v }: Hsv) {
  return toHex(
    [5, 3, 1].map((n) => {
      const k = (n + h / 60) % 6;
      return 255 * (v - v * s * Math.max(0, Math.min(k, 4 - k, 1)));
    }),
  );
}
