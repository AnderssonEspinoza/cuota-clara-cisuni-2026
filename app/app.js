"use strict";
let state = { alertas: [], metricas: {} },
  selected = null;
const $ = (s) => document.querySelector(s),
  pct = (n) =>
    Number.isFinite(n)
      ? new Intl.NumberFormat("es-PE", {
          style: "percent",
          maximumFractionDigits: 1,
        }).format(n)
      : "Sin dato";
function el(tag, text, cls) {
  const n = document.createElement(tag);
  if (text !== undefined) n.textContent = text;
  if (cls) n.className = cls;
  return n;
}
function error(message) {
  $("#error").textContent = message;
  $("#error").hidden = false;
}
async function api(path, body) {
  const r = await fetch(
    path,
    body
      ? {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(body),
        }
      : {},
  );
  const d = await r.json();
  if (!r.ok) throw Error(d.error || "No se pudo cargar. Vuelve a intentarlo.");
  return d;
}
function renderList() {
  const q = $("#buscar").value.trim().toLowerCase(),
    filter = $("#filtro").value;
  const cases = state.alertas.filter(
    (c) =>
      c.codigo_cliente.toLowerCase().includes(q) &&
      (filter !== "alertas" || c.alerta) &&
      (filter !== "sin-gps" ||
        c.gps_cobertura === null ||
        c.gps_cobertura < 0.5),
  );
  $("#lista").replaceChildren();
  for (const c of cases) {
    const tr = el("tr");
    if (c.codigo_cliente === selected) tr.className = "selected";
    const td = el("td"),
      button = el("button", c.codigo_cliente);
    button.addEventListener("click", () => select(c.codigo_cliente));
    button.setAttribute("aria-label", `Revisar contrato ${c.codigo_cliente}`);
    td.append(button);
    tr.append(td, el("td", pct(c.probabilidad)));
    const status = el("td");
    status.append(
      el(
        "span",
        c.alerta ? "Prioritario" : "Seguimiento",
        "tag" + (c.alerta ? " priority" : ""),
      ),
    );
    tr.append(status);
    $("#lista").append(tr);
  }
  $("#vacio").hidden = cases.length > 0;
}
function select(id) {
  selected = id;
  const c = state.alertas.find((x) => x.codigo_cliente === id);
  const d = $("#detalle");
  d.replaceChildren(
    el("div", id, "case-id"),
    el("p", `${pct(c.probabilidad)} de riesgo estimado`, "case-risk"),
    el("h3", "Por qué revisar"),
    el("p", c.motivo),
    el("h3", "Próxima acción propuesta"),
    el("p", c.accion),
    el("div", c.gps, "quality"),
  );
  $("#caso-titulo").textContent = "Expediente";
  $("#estado").textContent = c.estado || "Por revisar";
  $("#preparar").disabled = false;
  $("#plan").hidden = true;
  $("#revisar").hidden = true;
  $("#feedback").textContent = "";
  renderList();
}
function renderMetrics() {
  const host = $("#metricas");
  host.replaceChildren();
  for (const [kind, label] of [
    ["contrato", "Por contrato"],
    ["cuota", "Por cuota"],
  ]) {
    const m = state.metricas[kind];
    if (!m) continue;
    const box = el("div", undefined, "metric-table");
    box.append(
      el("h3", label),
      el(
        "p",
        `Corte de validación: ${m.corte_validacion}. ${m.pagos.n} casos; ${m.pagos.positivos} atrasos reales.`,
      ),
    );
    const table = el("table"),
      head = el("thead"),
      hr = el("tr");
    ["Modelo", "Recall@20%", "Precisión@20%", "Brier ↓"].forEach((x) =>
      hr.append(el("th", x)),
    );
    head.append(hr);
    table.append(head);
    const body = el("tbody");
    for (const [key, name] of [
      ["pagos", "Sólo pagos"],
      ["pagos_gps", "Pagos + GPS"],
    ]) {
      const r = el("tr"),
        a = m[key];
      [name, pct(a.recall20), pct(a.precision20), a.brier.toFixed(3)].forEach(
        (x) => r.append(el("td", x)),
      );
      body.append(r);
    }
    table.append(body);
    box.append(
      table,
      el(
        "p",
        `Cambio en recall: ${(m.delta_recall20 * 100).toFixed(1)} puntos porcentuales. Seleccionado: ${m.modelo_elegido === "pagos_gps" ? "pagos + GPS" : "sólo pagos"}.`,
      ),
    );
    host.append(box);
  }
}
for (const b of document.querySelectorAll("[data-view]"))
  b.addEventListener("click", () => {
    for (const v of document.querySelectorAll(".view"))
      v.hidden = v.id !== b.dataset.view;
    for (const n of document.querySelectorAll("[data-view]"))
      n.classList.toggle("nav-active", n === b);
  });
$("#buscar").addEventListener("input", renderList);
$("#filtro").addEventListener("change", renderList);
$("#preparar").addEventListener("click", async () => {
  try {
    $("#preparar").disabled = true;
    const p = await api("/api/plan", { capacidad: 20, cliente: selected });
    const a = p.acciones[0];
    if (!a) throw Error("No se encontró el caso. Selecciona otro contrato.");
    $("#plan").replaceChildren(
      el("h3", "Borrador para revisión"),
      el("p", a.accion),
      el("blockquote", a.mensaje_borrador),
      el(
        "p",
        a.revisar_senal
          ? "Verificar cobertura GPS antes de interpretar actividad."
          : "Comprobar contexto y saldo antes del contacto.",
      ),
    );
    $("#plan").hidden = false;
    $("#revisar").hidden = false;
  } catch (e) {
    error(e.message);
  } finally {
    $("#preparar").disabled = false;
  }
});
$("#revisar").addEventListener("click", async () => {
  try {
    const r = await api("/api/revisar", { cliente: selected });
    $("#feedback").textContent = r.mensaje;
    $("#estado").textContent = "Revisado";
    state.alertas.find((a) => a.codigo_cliente === selected).estado =
      "Revisado";
  } catch (e) {
    error(e.message);
  }
});
$("#planificar").addEventListener("click", async () => {
  try {
    $("#planificar").disabled = true;
    $("#planificar").textContent = "Preparando…";
    const p = await api("/api/plan", {
      capacidad: Number($("#capacidad").value),
    });
    $("#traza").replaceChildren();
    for (const step of p.traza) {
      const li = el("li");
      const names = {
        consultar_predicciones: "Consultar el modelo",
        priorizar_por_riesgo: "Priorizar la cartera",
        verificar_calidad_gps: "Revisar la señal",
        proponer_gestion: "Preparar el contacto",
      };
      li.append(
        el("strong", names[step.herramienta]),
        el("span", step.resultado),
      );
      $("#traza").append(li);
    }
  } catch (e) {
    error(e.message);
  } finally {
    $("#planificar").disabled = false;
    $("#planificar").textContent = "Generar plan";
  }
});
$("#exportar").addEventListener("click", () => {
  const csv =
    "codigo_cliente,probabilidad\n" +
    state.alertas
      .filter((c) => c.alerta)
      .map((c) => `${c.codigo_cliente},${c.probabilidad.toFixed(8)}`)
      .join("\n");
  const url = URL.createObjectURL(
    new Blob([csv], { type: "text/csv;charset=utf-8" }),
  );
  const a = el("a");
  a.href = url;
  a.download = "prioridad_cobranzas.csv";
  a.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
});
api("/api/contexto")
  .then((d) => {
    state = d;
    $("#modo").textContent = d.modo;
    $("#total").textContent = d.alertas.length;
    $("#prioridad").textContent = d.alertas.filter((c) => c.alerta).length;
    $("#modelo").textContent =
      d.metricas.contrato?.modelo_elegido === "pagos_gps"
        ? "Pagos + GPS"
        : "Pagos";
    renderList();
    renderMetrics();
    if (d.alertas.length) select(d.alertas[0].codigo_cliente);
  })
  .catch((e) => error(e.message));
