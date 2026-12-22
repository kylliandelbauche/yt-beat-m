import { useState } from "react";
import type { CSSProperties, KeyboardEvent, PointerEvent } from "react";
import { fromHsv, parseHex, toHsv } from "./color";
import type { Hsv } from "./color";

const clamp = (value: number) => Math.max(0, Math.min(1, value));

/** Saturation/brightness square, hue slider and hexadecimal code. */
export function ColorPicker({
  label,
  value,
  onChange,
}: {
  label: string;
  value: string;
  onChange: (hex: string) => void;
}) {
  // Greys and black have no hue of their own: keep the one being used.
  const [hsv, setHsv] = useState<Hsv>(() => toHsv(value));
  const [draft, setDraft] = useState<string | null>(null);
  if (fromHsv(hsv) !== value) {
    const next = toHsv(value);
    setHsv(next.s ? next : { ...next, h: hsv.h });
  }

  function choose(next: Hsv) {
    setHsv(next);
    setDraft(null);
    onChange(fromHsv(next));
  }
  function point(event: PointerEvent<HTMLDivElement>) {
    const box = event.currentTarget.getBoundingClientRect();
    choose({
      h: hsv.h,
      s: clamp((event.clientX - box.left) / box.width),
      v: clamp(1 - (event.clientY - box.top) / box.height),
    });
  }
  function move(event: KeyboardEvent) {
    const step = event.shiftKey ? 0.1 : 0.01;
    const [s, v] = {
      ArrowLeft: [-step, 0],
      ArrowRight: [step, 0],
      ArrowUp: [0, step],
      ArrowDown: [0, -step],
    }[event.key] ?? [0, 0];
    if (!s && !v) return;
    event.preventDefault();
    choose({ h: hsv.h, s: clamp(hsv.s + s), v: clamp(hsv.v + v) });
  }
  const saturation = Math.round(hsv.s * 100),
    brightness = Math.round(hsv.v * 100);
  return (
    <div
      className="color-picker"
      style={
        {
          "--picker-hue": fromHsv({ h: hsv.h, s: 1, v: 1 }),
          "--picker-color": value,
          "--picker-x": `${hsv.s * 100}%`,
          "--picker-y": `${(1 - hsv.v) * 100}%`,
        } as CSSProperties
      }
    >
      <div
        className="color-square"
        role="slider"
        tabIndex={0}
        aria-label={`${label} : saturation et luminosité`}
        aria-valuemin={0}
        aria-valuemax={100}
        aria-valuenow={saturation}
        aria-valuetext={`Saturation ${saturation} %, luminosité ${brightness} %`}
        onKeyDown={move}
        onPointerDown={(event) => {
          if (event.button !== 0) return;
          event.currentTarget.setPointerCapture(event.pointerId);
          point(event);
        }}
        onPointerMove={(event) => {
          if (event.currentTarget.hasPointerCapture(event.pointerId))
            point(event);
        }}
      >
        <span aria-hidden="true" />
      </div>
      <input
        className="color-hue"
        type="range"
        min={0}
        max={359}
        step={1}
        value={Math.round(hsv.h) % 360}
        aria-label={`${label} : teinte`}
        onChange={(event) =>
          choose({ ...hsv, h: Number(event.target.value) })
        }
      />
      <label className="color-code">
        <span>Code couleur</span>
        <input
          type="text"
          spellCheck={false}
          autoComplete="off"
          maxLength={7}
          aria-label={`${label} : code couleur`}
          aria-invalid={draft !== null && !parseHex(draft)}
          value={draft ?? value}
          onChange={(event) => {
            const text = event.target.value;
            setDraft(text);
            // Three digits may be the start of six: they wait for confirmation.
            const hex = text.replace("#", "").length === 6 && parseHex(text);
            if (hex) onChange(hex);
          }}
          onBlur={() => {
            const hex = draft !== null && parseHex(draft);
            if (hex) onChange(hex);
            setDraft(null);
          }}
          onKeyDown={(event) => {
            if (event.key === "Enter") event.currentTarget.blur();
          }}
        />
      </label>
    </div>
  );
}
