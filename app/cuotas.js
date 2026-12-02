"use strict";

function iniciarCuotas(datos) {
  const numero = new Intl.NumberFormat("es-PE");
  const plazo = new Intl.DateTimeFormat("es-PE", { day: "numeric", month: "short", timeZone: "UTC" });
  const cuotas = datos.alertas.flatMap((contrato) =>
    (contrato.cuotas || []).map((cuota) => ({ ...cuota, contrato })),
  );
  cuotas.sort((a, b) => b.probabilidad - a.probabilidad
    || a.fecha_esperada.localeCompare(b.fecha_esperada)
    || a.contrato.codigo_cliente.localeCompare(b.contrato.codigo_cliente));
  const top = Math.ceil(cuotas.length * 0.2);
  cuotas.forEach((c, i) => { c.prioritaria ??= i < top; });

  const campoBuscar = $("#cuota-buscar");
  const campoFecha = $("#cuota-vencimiento");
  const campoPrioridad = $("#cuota-prioridad");
  const campoEstado = $("#cuota-estado");
  const lista = $("#cuota-lista");
  const detalle = $("#cuota-detalle");
  const antecedentes = $("#cuota-antecedentes");
  const contexto = $("#cuota-contexto");
  const guia = $("#cuota-guia");
  const preparar = $("#cuota-preparar");
  const revisar = $("#cuota-revisar");
  const plan = $("#cuota-plan");
  const respuesta = $("#cuota-respuesta");
  const ayuda = $("#guia-cuota");
  let seleccionada;
  let generando;
  let registrando;

  function fecha(cuota) {
    return plazo.format(new Date(cuota.fecha_esperada + "T00:00:00Z"));
  }

  function nombre(cuota) {
    return "Cuota " + cuota.n_cuota;
  }

  function solicitud(cuota) {
    return {
      cliente: cuota.contrato.codigo_cliente,
      cuota: cuota.n_cuota,
      vencimiento: cuota.fecha_esperada,
    };
  }

  function mostrarDetalle(cuota) {
    seleccionada = cuota;
    plan.replaceChildren();
    plan.hidden = true;
    revisar.hidden = true;
    preparar.hidden = !cuota;
    preparar.disabled = Boolean(cuota && generando === cuota);
    preparar.textContent = "Preparar borrador";
    respuesta.textContent = "";
    guia.hidden = true;
    contexto.hidden = !cuota;
    contexto.open = false;
    antecedentes.replaceChildren();
    if (!cuota) {
      detalle.replaceChildren(el("h2", "Detalle de la cuota"),
        el("p", "Prueba otros filtros para abrir una cuota."));
      return;
    }
    const contrato = cuota.contrato;
    const estado = el("span", cuota.revisada ? "Revisada" : "Por revisar", "tag");
    estado.id = "cuota-estado-detalle";
    const cabecera = el("div", undefined, "cuota-identidad");
    cabecera.append(el("span", contrato.codigo_cliente), estado);
    const titulo = el("h2", nombre(cuota));
    titulo.tabIndex = -1;
    const lecturas = el("dl", undefined, "cuota-datos");
    for (const [etiqueta, valor] of [["Vencimiento", fecha(cuota)], ["Riesgo estimado", pct(cuota.probabilidad)]]) {
      const grupo = el("div");
      grupo.append(el("dt", etiqueta), el("dd", valor));
      lecturas.append(grupo);
    }
    detalle.replaceChildren(cabecera, titulo, lecturas,
      el("h3", "Por qué revisar"), el("p", contrato.motivo),
      el("h3", "Qué puedes hacer"), el("p", contrato.accion));

    const dias = contrato.hist_atraso_ultima;
    const historial = el("ul", undefined, "cuota-historial");
    historial.append(
      el("li", Number.isFinite(dias) ? "Atraso observado en la última cuota: " + dias + " días."
        : "Atraso de la última cuota: sin dato."),
      el("li", contrato.pendientes === 1 ? "1 cuota anterior sin completar al corte."
        : contrato.pendientes + " cuotas anteriores sin completar al corte."),
    );
    antecedentes.append(historial);
    if (datos.gps_rango) antecedentes.append(seccionGps(contrato.codigo_cliente, "cuota"));
  }

  function filtradas() {
    const consulta = campoBuscar.value.trim().toLowerCase();
    return cuotas.filter((c) => c.contrato.codigo_cliente.toLowerCase().includes(consulta)
      && (!campoFecha.value || (c.fecha_esperada < "2026-11-09" ? "primera" : "segunda") === campoFecha.value)
      && (!campoPrioridad.value || (c.prioritaria ? "prioritaria" : "seguimiento") === campoPrioridad.value)
      && (!campoEstado.value || (c.revisada ? "revisada" : "pendiente") === campoEstado.value));
  }

  function dibujarLista(visibles) {
    const filas = document.createDocumentFragment();
    for (const c of visibles) {
      const fila = el("tr");
      if (c === seleccionada) fila.className = "selected";
      const celda = el("td");
      const ver = el("button", nombre(c), "cuota-abrir");
      ver.type = "button";
      ver.setAttribute("aria-label", "Ver cuota " + c.n_cuota + " del contrato " + c.contrato.codigo_cliente);
      if (c === seleccionada) ver.setAttribute("aria-current", "true");
      ver.append(el("span", c.contrato.codigo_cliente, "cuota-codigo"));
      ver.addEventListener("click", () => {
        if (seleccionada !== c) mostrarDetalle(c);
        dibujarLista(visibles);
        detalle.querySelector("h2").focus();
      });
      celda.append(ver);
      const riesgo = el("td");
      riesgo.append(el("strong", pct(c.probabilidad)));
      if (c.prioritaria) riesgo.append(el("span", "Prioritaria", "tag priority cuota-etiqueta"));
      fila.append(celda, el("td", fecha(c)), riesgo, el("td", c.revisada ? "Revisada" : "Por revisar"));
      filas.append(fila);
    }
    lista.replaceChildren(filas);
  }

  function actualizar() {
    const visibles = filtradas();
    if (!visibles.includes(seleccionada)) mostrarDetalle(visibles[0]);
    dibujarLista(visibles);
    $("#cuota-vacio").hidden = visibles.length > 0;
    const ejemplos = datos.modo === "Demo sintética" ? " de ejemplo" : "";
    $("#cuota-resultados").textContent = numero.format(visibles.length)
      + (visibles.length === 1 ? " cuota" : " cuotas") + ejemplos;
  }

  function limpiar() {
    for (const campo of [campoBuscar, campoFecha, campoPrioridad, campoEstado]) campo.value = "";
  }

  campoBuscar.addEventListener("input", actualizar);
  for (const campo of [campoFecha, campoPrioridad, campoEstado]) campo.addEventListener("change", actualizar);
  $("#cuota-limpiar").addEventListener("click", () => {
    limpiar();
    actualizar();
    campoBuscar.focus();
  });
  ayuda.disabled = !cuotas.length;
  ayuda.addEventListener("click", () => {
    limpiar();
    mostrarDetalle(cuotas[0]);
    actualizar();
    guia.hidden = false;
    preparar.focus();
  });

  preparar.addEventListener("click", async () => {
    const cuota = seleccionada;
    if (!cuota || generando) return;
    generando = cuota;
    preparar.disabled = true;
    respuesta.textContent = "Preparando borrador…";
    try {
      const resultado = await api("/api/plan", { capacidad: 20, ...solicitud(cuota) });
      if (cuota !== seleccionada) return;
      const propuesta = resultado.acciones[0];
      plan.replaceChildren(el("h3", "Borrador para revisión"), el("blockquote", propuesta.mensaje_borrador));
      plan.hidden = false;
      revisar.hidden = cuota.revisada;
      revisar.disabled = false;
      respuesta.textContent = "Borrador listo para revisión humana.";
    } catch (error) {
      if (cuota === seleccionada) respuesta.textContent = error.message;
    } finally {
      generando = undefined;
      preparar.disabled = false;
    }
  });

  revisar.addEventListener("click", async () => {
    const cuota = seleccionada;
    if (!cuota || registrando) return;
    registrando = cuota;
    revisar.disabled = true;
    try {
      const resultado = await api("/api/revisar", solicitud(cuota));
      cuota.revisada = true;
      actualizar();
      if (cuota !== seleccionada) return;
      $("#cuota-estado-detalle").textContent = "Revisada";
      respuesta.textContent = resultado.mensaje;
      revisar.hidden = true;
      preparar.focus();
    } catch (error) {
      if (cuota === seleccionada) respuesta.textContent = error.message;
    } finally {
      registrando = undefined;
      revisar.disabled = false;
    }
  });

  mostrarDetalle(cuotas[0]);
  actualizar();
}
