import { expect, test } from "@playwright/test";

test("désactiver la coupe du blanc, garder la position et retrouver le choix", async ({
  page,
}) => {
  const open = async () => {
    await page.goto("/");
    await page.getByRole("button", { name: "Réglages", exact: true }).click();
    const dialog = page.getByRole("dialog", { name: "Réglages", exact: true });
    await dialog
      .getByRole("button", { name: "Bibliothèque", exact: true })
      .click();
    return dialog.getByRole("checkbox", {
      name: "Couper le blanc au début des prods",
    });
  };
  let option = await open();
  await expect(option).toBeChecked();
  await option.scrollIntoViewIfNeeded();
  const before = await option.boundingBox();
  await option.click();
  await expect(option).not.toBeChecked();
  await expect(option).toBeFocused();
  expect(await option.boundingBox()).toEqual(before);
  if (process.env.SHOT) await page.screenshot({ path: process.env.SHOT });

  option = await open();
  await expect(option).toBeEnabled();
  await expect(option).not.toBeChecked();

  await page.route("**/api/import-settings", (route) =>
    route.request().method() === "PUT"
      ? route.fulfill({ status: 400, json: { detail: "Disque indisponible." } })
      : route.fallback(),
  );
  await option.scrollIntoViewIfNeeded();
  const saved = await option.boundingBox();
  await option.click();
  await expect(page.getByText("Disque indisponible.")).toBeVisible();
  await expect(option).not.toBeChecked();
  expect(await option.boundingBox()).toEqual(saved);
  await page.unroute("**/api/import-settings");

  await option.click();
  await expect(option).toBeChecked();
});
