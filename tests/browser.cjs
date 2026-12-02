const { chromium } = require(process.env.PLAYWRIGHT_MODULE || "playwright");
const assert = require("node:assert/strict"),
  fs = require("node:fs"),
  path = require("node:path");
(async () => {
  const root = path.resolve(__dirname, "..");
  const browser = await chromium.launch({
    headless: true,
    ...(process.env.BROWSER_EXECUTABLE
      ? { executablePath: process.env.BROWSER_EXECUTABLE }
      : {}),
  });
  const page = await browser.newPage({
    viewport: { width: 1440, height: 1050 },
  });
  const errors = [];
  page.on("pageerror", (e) => errors.push(e.message));
  await page.goto(process.env.DEMO_URL || "http://127.0.0.1:8786");
  await page.getByRole("heading", { name: "Cuotas por revisar" }).waitFor();
  await page.getByText("24 cuotas de ejemplo", { exact: true }).waitFor();
  await page.getByLabel("Prioridad", { exact: true }).selectOption("prioritaria");
  assert.equal(await page.locator("#cuota-lista tr").count(), 5);
  await page.getByRole("button", { name: "Probar un caso", exact: true }).click();
  assert.equal(await page.locator("#cuota-lista tr").count(), 24);
  await page.getByRole("button", { name: "Preparar borrador", exact: true }).click();
  await page.getByRole("heading", { name: "Borrador para revisión", exact: true }).waitFor();
  await page.getByRole("button", { name: "Contratos", exact: true }).click();
  await page
    .getByRole("button", { name: "Revisar contrato DEMO001", exact: true })
    .waitFor();
  await page.getByLabel("Buscar contrato").fill("NO-EXISTE");
  assert(await page.locator("#vacio").isVisible());
  await page.getByLabel("Buscar contrato").fill("");
  await page.locator("#filtro").selectOption("alertas");
  assert.equal(await page.locator("#lista tr").count(), 3);
  await page
    .getByRole("button", { name: "Preparar gestión", exact: true })
    .click();
  await page.getByRole("heading", { name: "Borrador para revisión" }).waitFor();
  await page.getByRole("button", { name: "Registrar revisión humana" }).click();
  await page
    .locator("#feedback")
    .filter({ hasText: "No se envió ningún mensaje" })
    .waitFor();
  await page.getByLabel("Capacidad de atención").selectOption("30");
  await page.getByRole("button", { name: "Generar plan", exact: true }).click();
  await page.locator("#traza li").last().waitFor();
  assert.equal(await page.locator("#traza li").count(), 3);
  const download = page.waitForEvent("download");
  await page.getByRole("button", { name: "Exportar lista" }).click();
  const dl = await download;
  assert.equal(dl.suggestedFilename(), "prioridad_cobranzas.csv");
  await page.locator("#filtro").selectOption("todos");
  await page
    .getByRole("button", { name: "Revisar contrato DEMO002", exact: true })
    .click();
  await page.screenshot({
    path: path.join(root, "entrega/prototipo-desktop.png"),
    fullPage: true,
  });
  await page
    .getByRole("button", { name: "Validación del modelo", exact: true })
    .click();
  assert(
    await page
      .getByRole("heading", { name: "Prueba histórica del modelo" })
      .isVisible(),
  );
  await page
    .getByRole("button", { name: "Cortes y reglas", exact: true })
    .click();
  assert(
    await page
      .getByRole("heading", { name: "Una predicción, un corte verificable." })
      .isVisible(),
  );
  await page
    .getByRole("button", { name: "Contratos", exact: true })
    .click();
  await page.setViewportSize({ width: 390, height: 844 });
  assert(
    await page.evaluate(
      () => document.documentElement.scrollWidth <= innerWidth,
    ),
  );
  await page.screenshot({
    path: path.join(root, "entrega/prototipo-mobile.png"),
    fullPage: true,
  });
  for (const url of [
    "/privado/material.json",
    "/datos/millennium-cuotas-y-pagos-1nov.xlsx",
    "/../privado/material.json",
  ]) {
    const r = await page.request.get("http://127.0.0.1:8786" + url);
    assert.equal(r.status(), 404);
  }
  assert.deepEqual(errors, []);
  await browser.close();
  console.log(
    "OK: búsqueda, filtros, expediente, borrador, revisión, plan, exportación, navegación, móvil y privacidad de rutas.",
  );
})().catch((e) => {
  console.error(e);
  process.exit(1);
});
