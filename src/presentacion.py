"""Genera siete láminas PDF con métricas verificadas y una demo sintética."""

from pathlib import Path
import json, textwrap, os
import pandas as pd
from reportlab.pdfgen.canvas import Canvas
from reportlab.lib.colors import HexColor, Color
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from modelo import load

ROOT = Path(__file__).resolve().parents[1]
W, H = 1280, 720
INK = HexColor("#16345a")
BLUE = HexColor("#185a9d")
MUTED = HexColor("#4a6079")
PAPER = HexColor("#f2f6fa")
GREEN = HexColor("#0b6b59")
pdfmetrics.registerFont(
    TTFont(
        "DejaVu",
        os.environ.get(
            "DEJAVU_REGULAR", "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
        ),
    )
)
pdfmetrics.registerFont(
    TTFont(
        "DejaVuBold",
        os.environ.get(
            "DEJAVU_BOLD", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
        ),
    )
)


def main():
    m = json.loads((ROOT / "resultados/metricas.json").read_text())
    df = load()
    hist = df[df.vence < pd.Timestamp("2026-11-02")]
    refi = int(hist.comentario.eq("Refinanciada").sum())
    unpaid = int(hist.completo.isna().sum())
    contracts = int(df.cliente.nunique())
    out = ROOT / "entrega/Cuota-Clara-presentacion.pdf"
    c = Canvas(str(out), pagesize=(W, H))
    c.setTitle("Cuota Clara | HACK[CIS] UNI 2026")
    c.setAuthor("Cuota Clara")

    def text(x, y, t, size=22, color=INK, bold=False):
        c.setFillColor(color)
        c.setFont("DejaVuBold" if bold else "DejaVu", size)
        c.drawString(x, y, t)

    def lines(x, y, t, width=80, size=21, color=MUTED, gap=34):
        for paragraph in t.split("\n"):
            for line in textwrap.wrap(paragraph, width=width):
                text(x, y, line, size, color)
                y -= gap
            y -= 8
        return y

    def page(n, title, sub=None):
        c.setFillColor(PAPER)
        c.rect(0, 0, W, H, fill=1, stroke=0)
        c.setFillColor(BLUE)
        c.rect(0, H - 9, W, 9, fill=1, stroke=0)
        text(65, 640, title, 36, bold=True)
        if sub:
            text(65, 596, sub, 17, MUTED)
        text(65, 30, "Cuota Clara · HACK[CIS] UNI 2026 · Track Millennium", 12, MUTED)
        text(1170, 30, f"{n}/7", 12, MUTED)

    def box(x, y, w, h, title, body):
        c.setFillColor(HexColor("#ffffff"))
        c.roundRect(x, y, w, h, 12, fill=1, stroke=0)
        text(x + 24, y + h - 42, title, 23, bold=True)
        lines(x + 24, y + h - 85, body, width=max(15, int(w / 12)), size=18, gap=29)

    page(1, "Cuota Clara", "Cobranzas preventivas con evidencia y revisión humana")
    text(65, 480, "Anticipar la dificultad.", 52, bold=True)
    text(65, 411, "Preparar el contacto.", 52, bold=True)
    lines(
        68,
        320,
        "Un ranking de riesgo para decidir qué casos revisar, por qué y qué gestión de apoyo proponer.",
        width=68,
        size=26,
        gap=40,
    )
    text(
        68,
        160,
        "492 contratos  /  702 cuotas  /  2 cortes verificables",
        24,
        BLUE,
        bold=True,
    )
    text(
        68,
        105,
        "Prototipo local. Demostración pública con datos sintéticos.",
        17,
        MUTED,
    )
    c.showPage()
    page(
        2,
        "Del dato a una gestión revisable",
        "Modelo predictivo y herramientas locales; sin enviar datos a servicios externos",
    )
    box(
        65,
        270,
        350,
        260,
        "Pagos observables",
        "Cuotas anteriores al corte. Demoras, pagos parciales y saldo pendiente. Refinanciada no equivale a impaga.",
    )
    box(
        465,
        270,
        350,
        260,
        "GPS agregado",
        "Muestras de seis horas en domingos seleccionados. Movimiento y calidad de señal. Se descartan las coordenadas de las variables.",
    )
    box(
        865,
        270,
        350,
        260,
        "Prioridad y apoyo",
        "Probabilidad, selección por capacidad y motivo operativo. Borrador de contacto sujeto a revisión humana.",
    )
    lines(
        65,
        195,
        "Herramientas del asistente: consultar predicciones, priorizar riesgo, comprobar señal y proponer gestión. Modelo boosting; redacción con plantillas, sin LLM.",
        width=104,
        size=19,
        gap=31,
    )
    text(
        65,
        85,
        "Desarrollo con Codex: lectura del reto, modelos, pruebas y entregables.",
        15,
        MUTED,
    )
    c.showPage()
    page(
        3,
        "El tiempo forma parte del modelo",
        "La semana adicional cambia la información disponible, no reescribe el pasado",
    )
    box(
        65,
        315,
        550,
        230,
        "Entregable 1 · contrato",
        "492 filas. Corte al 1 de noviembre. No admite GPS ni pagos posteriores a ese corte.",
    )
    box(
        665,
        315,
        550,
        230,
        "Entregable 2 · cuota",
        "702 filas. Vencimientos del 2 al 15. GPS del 8 nov sólo para cuotas del 9 al 15; pagos congelados al 1 nov.",
    )
    lines(
        65,
        245,
        "Validación purgada: las etiquetas del entrenamiento ya habían madurado cuando empieza la validación. Las variables sólo usan información anterior al vencimiento y al corte.",
        width=100,
        size=21,
        gap=34,
    )
    text(
        65,
        98,
        "Sin señal se conserva como desconocido; jamás como cero kilómetros.",
        21,
        GREEN,
        bold=True,
    )
    c.showPage()
    page(
        4,
        "¿Las señales GPS mejoran la anticipación?",
        "Resultados retrospectivos de selección; todavía no hay resultados reales de noviembre",
    )
    y = 532
    for kind, title in [("contrato", "Contrato"), ("cuota", "Cuota")]:
        r = m[kind]
        text(65, y, title, 24, bold=True)
        text(
            280,
            y,
            f"Validación {r['corte_validacion']} · {r['pagos']['n']} casos · {r['pagos']['positivos']} atrasos",
            17,
            MUTED,
        )
        y -= 50
        for name, label in [("pagos", "Sólo pagos"), ("pagos_gps", "Pagos + GPS")]:
            a = r[name]
            v = a["recall20"] or 0
            text(90, y, label, 18)
            c.setFillColor(HexColor("#dce7f1"))
            c.roundRect(300, y - 5, 600, 22, 4, fill=1, stroke=0)
            c.setFillColor(BLUE if name == "pagos" else GREEN)
            c.roundRect(300, y - 5, 600 * v, 22, 4, fill=1, stroke=0)
            text(930, y, f"{v:.1%}", 22, bold=True)
            text(1050, y, f"{a['aciertos_top20']}/{a['positivos']}", 16, MUTED)
            y -= 42
        text(
            90,
            y,
            f"Elegido: {'pagos + GPS' if r['modelo_elegido']=='pagos_gps' else 'sólo pagos'}. Cambio de recall: {r['delta_recall20']*100:+.1f} puntos.",
            16,
            MUTED,
        )
        y -= 64
    lines(
        65,
        100,
        "Recall@20% mide cuántos atrasos se capturan al revisar el 20% de mayor riesgo. No es exactitud general. La muestra y el único holdout limitan las conclusiones.",
        width=110,
        size=15,
        gap=24,
    )
    c.showPage()
    page(
        5,
        "De la alerta al siguiente paso",
        "Demostración del prototipo con casos sintéticos, sin mostrar contratos reales",
    )
    img = ROOT / "entrega/prototipo-desktop.png"
    if img.exists():
        c.drawImage(
            str(img),
            65,
            108,
            width=800,
            height=450,
            preserveAspectRatio=True,
            anchor="c",
            mask="auto",
        )
    lines(
        915,
        520,
        "1. Elegir un caso\n2. Leer motivo y cobertura\n3. Preparar contacto\n4. Registrar revisión",
        width=24,
        size=20,
        gap=35,
    )
    text(
        65,
        75,
        "El prototipo no envía mensajes, ejecuta sanciones ni bloquea vehículos.",
        17,
        MUTED,
    )
    c.showPage()
    page(
        6,
        "Un hallazgo que cambia la operación",
        "No conviene gestionar como impago todo lo que carece de pago visible",
    )
    text(65, 480, str(refi), 92, BLUE, bold=True)
    text(340, 488, "cuotas históricas refinanciadas", 30, bold=True)
    lines(
        340,
        430,
        f"De {unpaid} cuotas históricas sin completar al corte, {refi} figuran refinanciadas. Su definición oficial indica que no deben tratarse como impagas.",
        width=59,
        size=23,
        gap=36,
    )
    lines(
        65,
        285,
        "Separar el estado contractual del calendario de la cuota evita contactos equivocados. El cambio de regla excluye de la cohorte evaluada los contratos en mora, incluidas refinanciadas: se respeta la plantilla oficial.",
        width=93,
        size=23,
        gap=37,
    )
    text(
        65,
        115,
        "Implicación: conciliar antes de contactar; confirmar antes de sancionar.",
        21,
        GREEN,
        bold=True,
    )
    c.showPage()
    page(
        7,
        "De prototipo a piloto medible",
        "Entrega reproducible, límites explícitos y una siguiente decisión concreta",
    )
    box(
        65,
        280,
        550,
        270,
        "Entrega",
        "Código MIT y demo sintética. Dos CSV con plantillas exactas. PDF de siete láminas y video de menos de un minuto. Pruebas temporales y de interfaz.",
    )
    box(
        665,
        280,
        550,
        270,
        "Piloto propuesto",
        "Comparar pago habitual y contacto preventivo con revisión humana. Medir promesas cumplidas, recuperación y costo por gestión. No hay impacto económico probado aún.",
    )
    lines(
        65,
        210,
        "Costo del prototipo: sin APIs pagadas ni LLM; ejecución local. El piloto requiere infraestructura aprobada, conectividad GPS y tiempo de gestores. Ventanas de seis horas y holdout único no validan causalidad ni kilometraje semanal.",
        width=112,
        size=18,
        gap=29,
    )
    text(
        65,
        78,
        "Fuentes: hackcis.lat/tracks/fintech · hackcis.lat/bases · aviso oficial 30 nov",
        13,
        MUTED,
    )
    c.showPage()
    c.save()
    (ROOT / "resultados/hallazgo.json").write_text(
        json.dumps(
            dict(
                contratos=contracts,
                cuotas_historia=len(hist),
                refinanciadas=refi,
                sin_completar=unpaid,
            ),
            indent=2,
        )
    )
    print(out)


if __name__ == "__main__":
    main()
