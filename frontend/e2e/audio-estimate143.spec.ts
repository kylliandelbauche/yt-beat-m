import { expect, test } from "@playwright/test";
import { mkdtemp, rm } from "node:fs/promises";
import { tmpdir } from "node:os";
import path from "node:path";

test("BPM et tonalité estimés après l’import, signalés puis confirmés sans décaler la fiche", async ({
  page,
}) => {
  const original = (await (await page.request.get("/api/library")).json())
    .library.root;
  const root = await mkdtemp(path.join(tmpdir(), "audio-estimate-"));
  const token = (await (await page.request.get("/api/session")).json()).token;
  const headers = { Origin: "http://127.0.0.1:8767", "X-Session-Token": token };
  try {
    expect(
      (
        await page.request.post("/api/library", {
          headers,
          data: { path: root, create: true, name: "Estimation de test" },
        })
      ).ok(),
    ).toBe(true);
    await page.goto("/");
    await page
      .getByRole("textbox", { name: "Lien YouTube de la prod", exact: true })
      .fill("https://youtu.be/AUDIOGUESS1");
    await page
      .getByRole("button", { name: "Importer la prod", exact: true })
      .click();
    const panel = page.locator(".beat-details");
    const bpm = panel.getByLabel("BPM", { exact: true });
    // The estimate arrives after publication, without reopening the panel.
    await expect(bpm).toHaveValue("140", { timeout: 15000 });
    const key = panel.getByRole("button", { name: /^Tonalité : D minor$/ });
    await expect(key).toBeVisible();
    await expect(panel.getByText("BPM ≈", { exact: true })).toBeVisible();
    await expect(key).toHaveAttribute("title", /Deuxième plus probable : /);
    // The second proposal is visible, and fits even with the longest names.
    const value = key.locator(".cell-value");
    await expect(value).toHaveText(/^D minor \/ [A-G][#b]? (minor|major)$/);
    const overflow = await value.evaluate(async (cell) => {
      // The app's own font: a slow first load may leave a wider system font on this page.
      for (const weight of ["400", "600"]) {
        const url = `url(/fonts/inter-${weight}.ttf)`;
        document.fonts.add(
          await new FontFace("Measured", url, { weight }).load(),
        );
      }
      const longest = cell.cloneNode() as HTMLElement;
      longest.innerHTML = "G# minor<small> / D# minor</small>";
      cell.after(longest);
      longest.style.fontFamily = "Measured";
      longest.querySelector("small")!.style.fontFamily = "Measured";
      const range = document.createRange();
      range.selectNodeContents(longest);
      const extra =
        range.getBoundingClientRect().right -
        longest.getBoundingClientRect().right;
      longest.remove();
      return extra;
    });
    expect(overflow).toBeLessThanOrEqual(0);
    const boxes = () =>
      panel.locator(".music-cell").evaluateAll((cells) =>
        cells.map((cell) => {
          const { x, y, width, height } = cell.getBoundingClientRect();
          return [x, y, width, height].map(Math.round);
        }),
      );
    const labels = await panel
      .locator(".music-cell > span:first-child")
      .evaluateAll((spans) =>
        spans.map((span) => span.getBoundingClientRect().height),
      );
    // One line each: a wrapped label would shift the values.
    expect(labels).toEqual([16, 16, 16]);
    const before = await boxes();
    await page.screenshot({
      path: test.info().outputPath("estimate.png"),
    });
    await panel
      .getByRole("button", { name: "Modifier la prod", exact: true })
      .click();
    await bpm.fill("70");
    await panel
      .getByRole("button", { name: "Enregistrer les modifications", exact: true })
      .click();
    await expect(panel.getByRole("status")).toContainText(
      "Informations enregistrées.",
    );
    await expect(panel.getByText("BPM", { exact: true })).toBeVisible();
    await expect(panel.getByText("BPM ≈")).toHaveCount(0);
    // Correcting the BPM leaves both key proposals in place.
    await expect(value).toHaveText(/^D minor \/ /);
    expect(await boxes()).toEqual(before);
  } finally {
    await page.request.post("/api/library", {
      headers,
      data: { path: original },
    });
    await rm(root, { recursive: true, force: true });
  }
});
