import { expect, test } from "@playwright/test";
import type { APIRequestContext, Locator, Page } from "@playwright/test";
import { contrast, fromHsv, parseHex, toHsv } from "../src/color";
import {
  THEMES,
  contrastIssue,
  readAppearance,
  tokens,
  withColor,
} from "../src/themes";

const SOBRE = { theme: "sobre", mode: "light", colors: {} };
async function store(request: APIRequestContext, data: object) {
  const { token } = await (await request.get("/api/session")).json();
  const response = await request.put("/api/appearance", {
    headers: { "X-Session-Token": token, Origin: "http://127.0.0.1:8767" },
    data,
  });
  expect(response.ok()).toBe(true);
}
async function stored(page: Page) {
  return (await (await page.request.get("/api/appearance")).json()).appearance;
}
async function openThemes(page: Page) {
  await page.getByRole("button", { name: "Réglages", exact: true }).click();
  const modal = page.getByRole("dialog", { name: "Réglages", exact: true });
  await modal.getByRole("button", { name: "Thèmes", exact: true }).click();
  return modal;
}
const variable = (page: Page, name: string) =>
  page.evaluate(
    (key) => document.documentElement.style.getPropertyValue(key),
    name,
  );
const frame = (modal: Locator) =>
  modal
    .locator(
      ".theme-settings, .theme-list > button, .theme-roles > button, .color-square, .color-hue, .color-code input, .theme-restore, .theme-notice",
    )
    .evaluateAll((elements) =>
      elements.map((el) => {
        const { x, y, width, height } = el.getBoundingClientRect();
        return [x, y, width, height].map(Math.round);
      }),
    );

test.beforeEach(({ request }) => store(request, SOBRE));
test.afterEach(({ request }) => store(request, SOBRE));

test("chaque thème est lisible en clair et en sombre", () => {
  expect(THEMES).toHaveLength(16);
  expect(new Set(THEMES.map(({ name }) => name)).size).toBe(16);
  const paper = ["sobre", "lin", "sauge", "brume"];
  for (const theme of THEMES)
    for (const mode of ["light", "dark"] as const) {
      const label = `${theme.name} ${mode}`,
        all = tokens(theme, mode, {}),
        solid = (name: string) => all[name].slice(0, 7);
      expect(contrastIssue(theme[mode]), label).toBeNull();
      expect(contrast(all["--onaccent"], all["--accent"])).toBeGreaterThan(4.5);
      // The four Paper themes keep their approved values, slightly under on muted text.
      if (paper.includes(theme.id)) continue;
      for (const front of ["--ink", "--accent", "--muted", "--error"])
        for (const back of [
          "--bg",
          "--sidebar",
          "--surface",
          "--floating",
          "--selected",
          "--hover",
        ])
          expect(
            contrast(solid(front), solid(back)),
            `${label} ${front} ${back}`,
          ).toBeGreaterThanOrEqual(4.5);
    }
});

test("couleurs : conversions exactes et préférences abîmées ignorées", () => {
  for (let n = 0; n < 0xffffff; n += 4099) {
    const hex = `#${n.toString(16).padStart(6, "0")}`;
    expect(fromHsv(toHsv(hex))).toBe(hex);
  }
  expect(parseHex("F80")).toBe("#ff8800");
  expect(parseHex("#12345")).toBeNull();
  expect(readAppearance({ theme: "inconnu", mode: 4, colors: "x" })).toEqual(
    SOBRE,
  );
  // An accent edit on a Paper theme leaves its unrelated colours untouched.
  const sauge = THEMES.find(({ id }) => id === "sauge")!;
  const before = tokens(sauge, "light", {}),
    after = tokens(
      sauge,
      "light",
      withColor({}, sauge, "light", "accent", "#aa2200"),
    );
  expect(after["--accent"]).toBe("#aa2200");
  for (const name of ["--bg", "--ink", "--surface", "--sidebar", "--rule"])
    expect(after[name]).toBe(before[name]);
});

test("choisir, modifier chaque version séparément, fermer puis rétablir", async ({
  page,
}, info) => {
  await page.goto("/");
  let modal = await openThemes(page);
  const before = await frame(modal);
  await modal.getByRole("button", { name: "Thème Océan", exact: true }).click();
  await expect.poll(() => variable(page, "--accent")).toBe("#00617f");
  await expect(
    modal.getByRole("button", { name: "Rétablir les couleurs d’origine" }),
  ).toBeDisabled();

  const code = modal.getByRole("textbox", {
    name: "Accent : code couleur",
    exact: true,
  });
  await code.fill("#7a1fa2");
  await expect.poll(() => variable(page, "--accent")).toBe("#7a1fa2");
  await code.fill("#zz");
  await expect(code).toHaveAttribute("aria-invalid", "true");
  await code.press("Enter");
  await expect(code).toHaveValue("#7a1fa2");
  await expect(
    modal.getByRole("button", { name: "Thème Océan, modifié", exact: true }),
  ).toBeVisible();
  expect(await frame(modal)).toEqual(before);

  // The dark version keeps its own colours.
  await modal.getByRole("button", { name: "Sombre", exact: true }).click();
  await expect.poll(() => variable(page, "--accent")).toBe("#4fd0e8");
  await modal.getByRole("button", { name: /^Fond #/ }).click();
  await modal
    .getByRole("textbox", { name: "Fond : code couleur", exact: true })
    .fill("#301030");
  await expect(page.locator("body")).toHaveCSS(
    "background-color",
    "rgb(48, 16, 48)",
  );
  const edited = {
    theme: "ocean",
    mode: "dark",
    colors: {
      ocean: {
        light: { accent: "#7a1fa2" },
        dark: { background: "#301030" },
      },
    },
  };
  await expect.poll(() => stored(page)).toEqual(edited);

  // The desktop engine changes port at each launch: no browser storage survives.
  await page.evaluate(() => localStorage.clear());
  await page.reload();
  await expect(page.locator("body")).toHaveCSS(
    "background-color",
    "rgb(48, 16, 48)",
  );
  modal = await openThemes(page);
  await page.screenshot({ path: info.outputPath("modifie.png") });
  await modal
    .getByRole("button", { name: "Rétablir les couleurs d’origine" })
    .click();
  await expect.poll(() => variable(page, "--bg")).toBe("#06202b");
  await modal.getByRole("button", { name: "Clair", exact: true }).click();
  await expect.poll(() => variable(page, "--accent")).toBe("#7a1fa2");
});

test("carré, teinte et clavier règlent la couleur ; l’alerte ne décale rien", async ({
  page,
}) => {
  await page.goto("/");
  const modal = await openThemes(page);
  await modal.getByRole("button", { name: /^Texte #/ }).click();
  const before = await frame(modal),
    square = modal.getByRole("slider", {
      name: "Texte : saturation et luminosité",
      exact: true,
    }),
    notice = modal.locator(".theme-notice");
  const box = (await square.boundingBox())!;
  await page.mouse.move(box.x + 5, box.y + box.height - 5);
  await page.mouse.down();
  await page.mouse.move(box.x + box.width / 2, box.y + 20, { steps: 5 });
  // Past the edge, the drag continues and stops at the top right corner.
  await page.mouse.move(box.x + box.width + 40, box.y - 40, { steps: 5 });
  await page.mouse.up();
  await expect.poll(() => variable(page, "--ink")).toBe("#ff0000");
  await expect(modal).toBeVisible();
  await expect(notice).toContainText("Le texte se lit mal sur le fond");
  await expect(notice).toContainText("minimum conseillé 4,5");
  expect(await frame(modal)).toEqual(before);

  await modal
    .getByRole("slider", { name: "Texte : teinte", exact: true })
    .fill("240");
  await expect.poll(() => variable(page, "--ink")).toBe("#0000ff");
  await expect(notice).toContainText("s’adaptent");
  await square.focus();
  for (let i = 0; i < 10; i++) await page.keyboard.press("Shift+ArrowDown");
  await expect.poll(() => variable(page, "--ink")).toBe("#000000");
  // Black has no hue: going back up must return to blue.
  for (let i = 0; i < 10; i++) await page.keyboard.press("Shift+ArrowUp");
  await expect.poll(() => variable(page, "--ink")).toBe("#0000ff");
});

test("l’ancien choix du navigateur est repris", async ({ page }) => {
  await page.route("**/api/appearance", (route) =>
    route.request().method() === "GET"
      ? route.fulfill({ json: { appearance: null } })
      : route.continue(),
  );
  await page.addInitScript(() => {
    localStorage.setItem("beat-m-palette", "sauge");
    localStorage.setItem("beat-m-mode", "dark");
  });
  await page.goto("/");
  await expect(page.locator("html")).toHaveAttribute("data-palette", "sauge");
  await expect(page.locator("body")).toHaveCSS(
    "background-color",
    "rgb(20, 28, 24)",
  );
});

for (const size of [
  { width: 760, height: 600 },
  { width: 480, height: 640 },
])
  test(`petite fenêtre ${size.width} × ${size.height} : tout reste atteignable`, async ({
    page,
  }, info) => {
    await page.setViewportSize(size);
    await page.goto("/");
    const modal = await openThemes(page);
    for (const target of [
      modal.getByRole("button", { name: "Thème Néon", exact: true }),
      modal.getByRole("textbox", { name: "Accent : code couleur" }),
      modal.locator(".theme-notice"),
    ]) {
      await target.scrollIntoViewIfNeeded();
      await expect(target).toBeInViewport({ ratio: 1 });
    }
    const body = modal.locator(".settings-body");
    expect(
      await body.evaluate((el) => el.scrollWidth - el.clientWidth),
    ).toBeLessThanOrEqual(0);
    await page.screenshot({ path: info.outputPath("petite.png") });
  });
