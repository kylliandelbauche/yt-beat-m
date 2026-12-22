import { useLayoutEffect, useRef, useState } from "react";
import { ColorPicker } from "./ColorPicker";
import { useTheme } from "./themeContext";
import {
  MINIMUM_CONTRAST,
  ROLES,
  THEMES,
  contrastIssue,
  isCustomized,
  resolveColors,
} from "./themes";
import type { Role } from "./themes";

const names: Record<Role, string> = {
  background: "le fond",
  panel: "les panneaux",
  text: "Le texte",
  accent: "L’accent",
};

export function ThemeSettings() {
  const { theme, mode, custom, error, ...change } = useTheme();
  const [role, setRole] = useState<Role>("accent");
  const list = useRef<HTMLDivElement>(null);
  useLayoutEffect(() => {
    list.current
      ?.querySelector('[aria-pressed="true"]')
      ?.scrollIntoView({ block: "nearest" });
  }, []);
  const colors = resolveColors(theme, mode, custom);
  const issue = contrastIssue(colors);
  const version = mode === "dark" ? "version sombre" : "version claire";
  return (
    <div className="theme-settings">
      <header>
        <div>
          <h3>Thèmes</h3>
          <p className="settings-intro">
            Choisis un thème, puis ajuste ses couleurs.
          </p>
        </div>
        <div className="theme-mode" role="group" aria-label="Mode d’affichage">
          <button
            aria-pressed={mode === "light"}
            onClick={() => change.setMode("light")}
          >
            Clair
          </button>
          <button
            aria-pressed={mode === "dark"}
            onClick={() => change.setMode("dark")}
          >
            Sombre
          </button>
        </div>
      </header>
      <div
        ref={list}
        className="theme-list"
        role="group"
        aria-label="Liste des thèmes"
      >
        {THEMES.map((item) => {
          const edited = isCustomized(custom, item.id, mode);
          const swatches = resolveColors(item, mode, custom);
          return (
            <button
              key={item.id}
              aria-label={`Thème ${item.name}${edited ? ", modifié" : ""}`}
              aria-pressed={item.id === theme.id}
              onClick={() => change.setTheme(item.id)}
            >
              <span className="theme-swatches" aria-hidden="true">
                {ROLES.map(({ id }) => (
                  <i key={id} style={{ background: swatches[id] }} />
                ))}
              </span>
              <span>{item.name}</span>
              {edited && <small>modifié</small>}
            </button>
          );
        })}
      </div>
      <section
        className="theme-editor"
        aria-label={`Couleurs de ${theme.name}, ${version}`}
      >
        <h4>
          {theme.name}, {version}
        </h4>
        <div className="theme-roles" role="group" aria-label="Couleur à régler">
          {ROLES.map(({ id, label }) => (
            <button
              key={id}
              aria-label={`${label} ${colors[id]}`}
              aria-pressed={id === role}
              onClick={() => setRole(id)}
            >
              <i aria-hidden="true" style={{ background: colors[id] }} />
              <span>
                {label}
                <small>{colors[id]}</small>
              </span>
            </button>
          ))}
        </div>
        <ColorPicker
          key={`${theme.id}-${mode}-${role}`}
          label={ROLES.find(({ id }) => id === role)!.label}
          value={colors[role]}
          onChange={(value) => change.setColor(role, value)}
        />
        <button
          className="theme-restore"
          disabled={!isCustomized(custom, theme.id, mode)}
          onClick={change.restore}
        >
          Rétablir les couleurs d’origine
        </button>
        <p className="theme-notice" role="status" data-warning={!!(error || issue)}>
          {error ||
            (issue
              ? `${names[issue.front]} se lit mal sur ${names[issue.back]} : contraste de ${(Math.floor(issue.ratio * 10) / 10).toLocaleString("fr")} pour 1, minimum conseillé ${MINIMUM_CONTRAST.toLocaleString("fr")}.`
              : "Bordures, survols et textes secondaires s’adaptent à ces quatre couleurs.")}
        </p>
      </section>
    </div>
  );
}
