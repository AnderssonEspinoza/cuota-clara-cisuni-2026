/** Graba el prototipo público con casos de ejemplo y subtítulos. */
const { chromium } = require(process.env.PLAYWRIGHT_MODULE || "playwright");
const fs = require("node:fs");
const path = require("node:path");

async function main() {
  const root = path.resolve(__dirname, "..");
  const out = process.env.CUOTA_CLARA_GRABACION || path.join(root, "privado", "grabacion");
  fs.mkdirSync(out, { recursive: true });
  const browser = await chromium.launch({ executablePath: process.env.BROWSER_EXECUTABLE });
  try {
    const size = { width: 1440, height: 900 };
    const context = await browser.newContext({
      viewport: size, recordVideo: { dir: out, size }, reducedMotion: "reduce",
    });
    const page = await context.newPage();
    const nav = (name) => page.getByRole("button", { name, exact: true });
    await page.goto(process.env.DEMO_URL || "http://127.0.0.1:8786");
    await page.getByText("24 cuotas de ejemplo", { exact: true }).waitFor();
    await page.screenshot({ path: path.join(out, "cuotas.png") });
    await page.addStyleTag({ content: `
      #demo-caption{position:fixed;bottom:16px;left:15%;right:3%;z-index:999;
      background:#122d4b;color:#fff;text-align:center;padding:16px;
      border-radius:8px;font-size:22px;line-height:1.3;pointer-events:none}
    ` });
    await page.evaluate(() => {
      const caption = document.createElement("div");
      caption.id = "demo-caption";
      document.body.append(caption);
    });
    async function scene(text, seconds) {
      await page.locator("#demo-caption").evaluate((element, value) => {
        element.textContent = value;
      }, text);
      await page.waitForTimeout(seconds * 1000);
    }
    await scene("Cuota Clara anticipa dificultades de pago. La demo pública usa casos de ejemplo.", 5);
    await page.locator("#cuota-prioridad").selectOption("prioritaria");
    await scene("Cuotas: filtra el 20% de mayor riesgo y consulta cuándo vence cada cuota.", 6);
    await page.locator("#cuota-lista button").first().click();
    await page.locator("#cuota-preparar").click();
    await page.getByRole("heading", { name: "Borrador para revisión" }).waitFor();
    await page.locator("#cuota-plan").scrollIntoViewIfNeeded();
    await scene("El expediente explica el motivo de revisión y permite preparar un contacto para aprobación humana.", 8);
    await nav("Contratos").click();
    await page.locator("#filtro").selectOption("alertas");
    await page.evaluate(() => scrollTo(0, 0));
    await scene("Por contrato, el ranking anticipa quién puede cumplir siete días de atraso en las dos semanas siguientes.", 6);
    await nav("Validación del modelo").click();
    await page.evaluate(() => scrollTo(0, 0));
    await scene("En la prueba histórica por contrato, solo pagos detectó 89 de 142 atrasos. El GPS queda para consultar el mapa local.", 8);
    await nav("Cortes y reglas").click();
    await page.evaluate(() => scrollTo(0, 0));
    await scene("Entregamos 492 predicciones por contrato y 702 por cuota, con pagos disponibles al 1 de noviembre.", 6);
    const video = page.video();
    await context.close();
    await video.saveAs(path.join(out, "demo.webm"));
  } finally {
    await browser.close();
  }
}

main().catch((error) => {
  console.error(error);
  process.exitCode = 1;
});
