/** Grabación real del prototipo con Playwright. El audio se mezcla después con ffmpeg. */
const { chromium } = require(process.env.PLAYWRIGHT_MODULE || "playwright");
const fs = require("node:fs"),
  path = require("node:path");
(async () => {
  const root = path.resolve(__dirname, ".."),
    out = path.join(root, "privado/grabacion");
  fs.mkdirSync(out, { recursive: true });
  const browser = await chromium.launch({
    headless: true,
    ...(process.env.BROWSER_EXECUTABLE
      ? { executablePath: process.env.BROWSER_EXECUTABLE }
      : {}),
  });
  const context = await browser.newContext({
    viewport: { width: 1600, height: 900 },
    recordVideo: { dir: out, size: { width: 1600, height: 900 } },
    reducedMotion: "reduce",
  });
  const page = await context.newPage();
  await page.goto(process.env.DEMO_URL || "http://127.0.0.1:8786");
  await page.locator("#lista tr").first().waitFor();
  await page.addStyleTag({
    content:
      ".demo-caption{position:fixed;bottom:18px;left:12%;right:4%;z-index:999;background:rgba(10,31,54,.95);color:#fff;text-align:center;padding:13px 24px;border-radius:7px;font-size:22px;line-height:1.35;font-weight:500;pointer-events:none}",
  });
  await page.evaluate(() => {
    const c = document.createElement("div");
    c.className = "demo-caption";
    c.id = "demo-caption";
    document.body.append(c);
  });
  const start = Date.now();
  async function at(seconds, fn) {
    const wait = seconds * 1000 - (Date.now() - start);
    if (wait > 0) await page.waitForTimeout(wait);
    await fn();
  }
  const captions = [
    [0, "Cuota Clara ayuda a cobranzas a anticipar dificultades de pago."],
    [
      4.6,
      "Esta demostración usa casos sintéticos para proteger los datos del reto.",
    ],
    [9.3, "Concentramos la revisión en el 20% de mayor riesgo."],
    [16.5, "Cada caso muestra un motivo, calidad GPS y una acción de apoyo."],
    [
      21.8,
      "El asistente consulta, prioriza y prepara un borrador de contacto.",
    ],
    [27.8, "Una persona revisa la propuesta antes de actuar."],
    [31.2, "No se envían mensajes automáticamente."],
    [34.3, "Comparamos pagos frente a pagos + GPS con validación temporal."],
    [38.8, "Dos entregables: 492 contratos y 702 cuotas."],
    [44.1, "GPS de la semana nueva sólo antes del vencimiento."],
    [47.7, "Sin señal significa información desconocida."],
  ];
  const actions = [
    [9.5, () => page.locator("#filtro").selectOption("alertas")],
    [
      16.6,
      () =>
        page
          .getByRole("button", {
            name: "Revisar contrato DEMO002",
            exact: true,
          })
          .click(),
    ],
    [
      21.9,
      async () => {
        await page.locator("#planificar").click();
        await page.locator(".asistente").scrollIntoViewIfNeeded();
      },
    ],
    [
      25,
      async () => {
        await page.locator("#preparar").click();
        await page.locator("#plan").scrollIntoViewIfNeeded();
      },
    ],
    [28.5, () => page.locator("#revisar").click()],
    [
      34.4,
      async () => {
        await page
          .getByRole("button", { name: "Validación del modelo", exact: true })
          .click();
        await page.evaluate(() => scrollTo(0, 0));
      },
    ],
    [
      39,
      async () => {
        await page
          .getByRole("button", { name: "Cortes y reglas", exact: true })
          .click();
        await page.evaluate(() => scrollTo(0, 0));
      },
    ],
    [
      51,
      async () => {
        await page
          .getByRole("button", { name: "Casos por revisar", exact: true })
          .click();
        await page.evaluate(() => scrollTo(0, 0));
      },
    ],
  ];
  const events = [
    ...captions.map(([t, text]) => [
      t,
      () =>
        page
          .locator("#demo-caption")
          .evaluate((e, t) => (e.textContent = t), text),
    ]),
    ...actions,
  ].sort((a, b) => a[0] - b[0]);
  for (const [t, fn] of events) await at(t, fn);
  await at(54, async () => {});
  const video = page.video();
  await context.close();
  await video.saveAs(path.join(root, "privado/demo-sin-audio.webm"));
  await browser.close();
  console.log("Grabación guardada: privado/demo-sin-audio.webm");
})().catch((e) => {
  console.error(e);
  process.exit(1);
});
