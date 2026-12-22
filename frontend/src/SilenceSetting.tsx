import { useEffect, useState } from "react";
import { api } from "./api";

type ImportSettings = { trim_leading_silence: boolean };

export function SilenceSetting() {
  const [enabled, setEnabled] = useState<boolean | null>(null);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  useEffect(() => {
    const controller = new AbortController();
    void api<ImportSettings>("/api/import-settings", {
      signal: controller.signal,
    })
      .then((result) => setEnabled(result.trim_leading_silence))
      .catch((cause: unknown) => {
        if (!controller.signal.aborted)
          setError(
            cause instanceof Error ? cause.message : "Réglage indisponible.",
          );
      });
    return () => controller.abort();
  }, []);

  async function save(value: boolean) {
    setSaving(true);
    setError("");
    try {
      const result = await api<ImportSettings>("/api/import-settings", {
        method: "PUT",
        body: JSON.stringify({ trim_leading_silence: value }),
      });
      setEnabled(result.trim_leading_silence);
    } catch (cause: unknown) {
      setError(
        cause instanceof Error ? cause.message : "Réglage non enregistré.",
      );
    } finally {
      setSaving(false);
    }
  }

  return (
    <div className="silence-setting">
      <label>
        <input
          type="checkbox"
          checked={enabled ?? false}
          aria-describedby="silence-hint"
          aria-busy={saving}
          disabled={enabled === null}
          onChange={(event) => {
            if (!saving) void save(event.target.checked);
          }}
        />
        Couper le blanc au début des prods
      </label>
      <p id="silence-hint" role="status">
        {error || "Concerne les prochains imports, pas les fichiers existants."}
      </p>
    </div>
  );
}
