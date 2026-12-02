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
      (filter !== "alertas" || c.alerta),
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
let geografiaGps;
const fechaGps = new Intl.DateTimeFormat("es-PE", { dateStyle: "full", timeZone: "UTC" });
const fechaGpsBreve = new Intl.DateTimeFormat("es-PE", { day: "numeric", month: "short", timeZone: "UTC" });

function textoFechaGps(fecha, formato = fechaGps) {
  return formato.format(new Date(fecha + "T00:00:00Z"));
}

function centroDistrito(contorno) {
  let area = 0, x = 0, y = 0;
  for (let i = 1; i < contorno.length; i++) {
    const [x1, y1] = contorno[i - 1];
    const [x2, y2] = contorno[i];
    const cruz = x1 * y2 - x2 * y1;
    area += cruz;
    x += (x1 + x2) * cruz;
    y += (y1 + y2) * cruz;
  }
  return [x / (3 * area), y / (3 * area)];
}

function mapaGps(geografia, gps, sufijo, actividad) {
  const distritos = new Map(geografia.features.map((f) => [
    f.properties.id,
    { nombre: f.properties.distrito, coordenadas: f.geometry.coordinates, centro: centroDistrito(f.geometry.coordinates[0]) },
  ]));
  const observados = new Set(gps.distritos);
  const centros = gps.distritos.map((id) => distritos.get(id).centro);
  const pasos = (gps.recorridos || []).flatMap((recorrido) =>
    recorrido.slice(1).map((destino, i) => [recorrido[i], destino]));
  const franjas = (gps.franjas_recorrido || []).flat();
  const canvas = el("canvas", undefined, "gps-mapa");
  canvas.width = 720;
  canvas.height = 470;
  canvas.tabIndex = 0;
  canvas.setAttribute("role", "img");
  canvas.setAttribute("aria-label", "Mapa distrital de Lima y Callao con actividad GPS observada");
  canvas.setAttribute("aria-describedby", "gps-ayuda-mapa-" + sufijo);
  const ctx = canvas.getContext("2d");
  const lectura = el("details", undefined, "gps-zonas");
  const zonas = gps.distritos.map((id) => distritos.get(id).nombre);
  lectura.append(el("summary", "Distritos observados · " + zonas.length), el("p", zonas.join(" · ")));
  const campoDistrito = el("label", "Enfocar distrito", "gps-enfoque");
  const elegirDistrito = el("select");
  elegirDistrito.append(el("option", "Todos los distritos"));
  elegirDistrito.options[0].value = "";
  const idsPorNombre = [...gps.distritos].sort((a, b) =>
    distritos.get(a).nombre.localeCompare(distritos.get(b).nombre, "es"));
  for (const id of idsPorNombre) {
    const opcion = el("option", distritos.get(id).nombre);
    opcion.value = String(id);
    elegirDistrito.append(opcion);
  }
  campoDistrito.append(elegirDistrito);
  const mapa = el("div", undefined, "gps-mapa-marco");
  const contenidoGps = el("div");
  const vista = el("div", undefined, "gps-mapa-vista");
  const figura = el("figure", undefined, "gps-figura");
  const dialogo = el("dialog", undefined, "gps-dialogo");
  const titulo = el("h3", "Distritos observados en Lima y Callao");
  titulo.id = "gps-dialogo-titulo-" + sufijo;
  dialogo.setAttribute("aria-labelledby", titulo.id);
  const cabecera = el("div", undefined, "gps-dialogo-cabecera");
  const boton = (texto, etiqueta = texto) => {
    const control = el("button", texto, "secondary");
    control.type = "button";
    control.setAttribute("aria-label", etiqueta);
    return control;
  };
  const ampliar = boton("Ampliar mapa");
  const cerrar = boton("Cerrar mapa");
  const acercar = boton("+", "Acercar");
  const alejar = boton("−", "Alejar");
  const centrar = boton("Centrar");
  const controles = el("div", undefined, "gps-zoom");
  controles.append(alejar, acercar, centrar);
  vista.append(canvas, controles);
  cabecera.append(titulo, cerrar);
  dialogo.append(cabecera);
  const ayuda = el("p", pasos.length
    ? "Las flechas unen los centros de los distritos para mostrar el orden observado. La línea se corta donde falta señal suficiente."
    : "Las zonas azules tienen registros GPS. No hay cambios de distrito con señal suficiente para trazar un recorrido.");
  ayuda.id = "gps-ayuda-mapa-" + sufijo;
  let zoom = 1, desplazamientoX = 0, desplazamientoY = 0;
  let arrastre;
  let ventanaDibujo = 0;
  figura.append(el("p", textoFechaGps(gps.fecha) + " · Hora de Lima", "gps-mapa-fecha"));
  figura.append(campoDistrito);
  const avance = el("input");
  avance.type = "range";
  avance.min = "0";
  avance.max = String(pasos.length);
  avance.value = avance.max;
  let progreso = pasos.length;
  let reproduccion = 0;
  let instanteAnterior;
  const duracionPaso = 700;
  const reducirMovimiento = matchMedia("(prefers-reduced-motion: reduce)");
  const reproducir = boton("Reproducir");
  const reiniciar = boton("Volver al inicio");
  const textoPaso = el("p", undefined, "gps-paso");
  textoPaso.setAttribute("aria-live", "polite");
  if (pasos.length) {
    const etiquetaAvance = el("label", "Avance del recorrido", "gps-enfoque");
    etiquetaAvance.append(avance);
    const mandos = el("div", undefined, "gps-reproduccion");
    mandos.append(reproducir, reiniciar);
    figura.append(mandos, etiquetaAvance, textoPaso);
  }
  const pie = el("div", undefined, "gps-mapa-pie");
  pie.append(ayuda, ampliar);
  figura.append(vista, lectura, pie);
  contenidoGps.append(figura, actividad.seccion);
  mapa.append(contenidoGps, dialogo);

  function dibujar() {
    const enfocado = elegirDistrito.value ? Number(elegirDistrito.value) : null;
    const encuadre = enfocado === null ? centros : [distritos.get(enfocado).centro];
    const xs = encuadre.map(([x]) => x), ys = encuadre.map(([, y]) => y);
    const oeste = Math.min(...xs), este = Math.max(...xs);
    const sur = Math.min(...ys), norte = Math.max(...ys);
    const escala = zoom * Math.min(605 / Math.max(0.065, este - oeste + 0.04), 350 / Math.max(0.055, norte - sur + 0.04));
    const proyectar = ([x, y]) => [
      360 + desplazamientoX + (x - (oeste + este) / 2) * escala,
      235 + desplazamientoY - (y - (sur + norte) / 2) * escala,
    ];
    ctx.fillStyle = "#dcecf3";
    ctx.fillRect(0, 0, 720, 470);
    for (const [id, distrito] of distritos) {
      ctx.beginPath();
      for (const anillo of distrito.coordenadas) {
        ctx.moveTo(...proyectar(anillo[0]));
        for (const vertice of anillo.slice(1)) ctx.lineTo(...proyectar(vertice));
        ctx.closePath();
      }
      const observado = observados.has(id);
      ctx.fillStyle = id === enfocado ? "#65a9e1" : observado ? "#a4cfee" : "#f6f7f2";
      ctx.strokeStyle = observado ? "#4178a4" : "#a0b5c4";
      ctx.lineWidth = id === enfocado ? 3 : observado ? 1.8 : 1.1;
      ctx.fill("evenodd");
      ctx.stroke();
    }
    dibujarRecorrido(proyectar);
    dibujarNombres(proyectar, enfocado);
    ctx.fillStyle = "#fff";
    ctx.fillRect(17, 17, 42, 42);
    ctx.fillStyle = "#16345a";
    ctx.font = "600 20px sans-serif";
    ctx.fillText("↑N", 23, 45);
  }

  function dibujarRecorrido(proyectar) {
    const completos = Math.floor(progreso);
    const visibles = pasos.slice(0, completos);
    const fraccion = progreso - completos;
    const dibujados = new Set();
    function flecha([origen, destino], activa, proporcion = 1) {
      const [x, y] = proyectar(distritos.get(origen).centro);
      const [finX, finY] = proyectar(distritos.get(destino).centro);
      const largo = Math.hypot(finX - x, finY - y);
      if (largo < 3) return;
      const ux = (finX - x) / largo, uy = (finY - y) / largo;
      const ax = x - uy * 3, ay = y + ux * 3;
      const bx = ax + (finX - x) * proporcion, by = ay + (finY - y) * proporcion;
      const puntaX = ax + (bx - ax) * 0.58, puntaY = ay + (by - ay) * 0.58;
      const punta = Math.min(11, largo * proporcion / 3);
      ctx.strokeStyle = activa ? "#07355f" : "#286c9b";
      ctx.lineWidth = activa ? 5 : 2.8;
      ctx.lineCap = "round";
      ctx.beginPath();
      ctx.moveTo(ax, ay);
      ctx.lineTo(bx, by);
      ctx.stroke();
      ctx.fillStyle = ctx.strokeStyle;
      ctx.beginPath();
      ctx.moveTo(puntaX, puntaY);
      ctx.lineTo(puntaX - ux * punta - uy * punta / 2, puntaY - uy * punta + ux * punta / 2);
      ctx.lineTo(puntaX - ux * punta + uy * punta / 2, puntaY - uy * punta - ux * punta / 2);
      ctx.closePath();
      ctx.fill();
    }
    for (const paso of visibles) {
      const clave = paso.join(":");
      if (dibujados.has(clave)) continue;
      dibujados.add(clave);
      flecha(paso, false);
    }
    if (fraccion > 0 && !reducirMovimiento.matches) flecha(pasos[completos], true, fraccion);
    else if (visibles.length) flecha(visibles.at(-1), true);
  }

  function dibujarNombres(proyectar, enfocado) {
    const orden = enfocado === null ? idsPorNombre : [enfocado, ...idsPorNombre.filter((id) => id !== enfocado)];
    const ocupados = [{ izquierda: 12, derecha: 63, arriba: 12, abajo: 62 }];
    ctx.font = "600 18px sans-serif";
    ctx.textAlign = "center";
    for (const id of orden) {
      const distrito = distritos.get(id);
      const [x, y] = proyectar(distrito.centro);
      const semiancho = (ctx.measureText(distrito.nombre).width + 12) / 2;
      const caja = { izquierda: x - semiancho, derecha: x + semiancho, arriba: y - 16, abajo: y + 7 };
      if (caja.izquierda < 5 || caja.derecha > 715 || caja.arriba < 5 || caja.abajo > 465) continue;
      if (ocupados.some((otra) => caja.izquierda < otra.derecha && caja.derecha > otra.izquierda
        && caja.arriba < otra.abajo && caja.abajo > otra.arriba)) continue;
      ocupados.push(caja);
      ctx.strokeStyle = "#fff";
      ctx.lineWidth = 3.5;
      ctx.lineJoin = "round";
      ctx.fillStyle = "#133353";
      ctx.strokeText(distrito.nombre, x, y);
      ctx.fillText(distrito.nombre, x, y);
    }
    ctx.textAlign = "start";
  }

  function programarDibujo() {
    if (ventanaDibujo) return;
    ventanaDibujo = requestAnimationFrame(() => {
      ventanaDibujo = 0;
      dibujar();
    });
  }
  function reencuadrar() {
    desplazamientoX = desplazamientoY = 0;
    cambiarZoom(1);
  }
  function cambiarZoom(valor) {
    zoom = Math.min(4, Math.max(0.75, valor));
    alejar.disabled = zoom === 0.75;
    acercar.disabled = zoom === 4;
    programarDibujo();
  }
  acercar.addEventListener("click", () => cambiarZoom(zoom * 1.32));
  alejar.addEventListener("click", () => cambiarZoom(zoom / 1.32));
  centrar.addEventListener("click", reencuadrar);
  elegirDistrito.addEventListener("change", reencuadrar);
  function actualizarPaso() {
    if (!pasos.length) return;
    const indice = Math.ceil(progreso);
    const paso = pasos[indice - 1];
    const mensaje = paso ? "Paso " + indice + " de " + pasos.length + " · "
      + distritos.get(paso[0]).nombre + " → " + distritos.get(paso[1]).nombre
      : "Inicio del recorrido · " + distritos.get(pasos[0][0]).nombre;
    const visible = reducirMovimiento.matches ? Math.floor(progreso) : progreso;
    const actual = Math.max(0, Math.ceil(visible) - 1);
    const franja = franjas[actual];
    let detalle = mensaje;
    if (franja) {
      const proporcion = visible - actual;
      const extremo = proporcion === 1 ? 1 : 0;
      const distrito = distritos.get(pasos[actual][extremo]).nombre;
      const horaObservada = franja[extremo];
      const posicion = franja[0] + (franja[1] - franja[0]) * proporcion + intervaloRuta / 2;
      actividad.marcar(posicion, distrito, horaObservada);
      detalle += " · GPS en " + distrito + " · " + textoFranjaRuta(horaObservada);
    }
    avance.value = String(indice);
    if (textoPaso.textContent !== detalle) {
      textoPaso.textContent = detalle;
      avance.setAttribute("aria-valuetext", detalle);
    }
    programarDibujo();
  }

  function pausar() {
    cancelAnimationFrame(reproduccion);
    reproduccion = 0;
    instanteAnterior = undefined;
    reproducir.textContent = "Reproducir";
    reproducir.setAttribute("aria-label", "Reproducir");
    textoPaso.setAttribute("aria-live", "polite");
  }

  function reproducirCuadro(instante) {
    if (!canvas.isConnected || !canvas.offsetWidth) {
      pausar();
      return;
    }
    if (instanteAnterior !== undefined) {
      progreso = Math.min(pasos.length, progreso + Math.min(100, instante - instanteAnterior) / duracionPaso);
      actualizarPaso();
    }
    instanteAnterior = instante;
    if (progreso < pasos.length) reproduccion = requestAnimationFrame(reproducirCuadro);
    else pausar();
  }

  reproducir.addEventListener("click", () => {
    if (reproduccion) {
      pausar();
      return;
    }
    if (progreso === pasos.length) progreso = 0;
    if (elegirDistrito.value) {
      elegirDistrito.value = "";
      reencuadrar();
    }
    reproducir.textContent = "Pausar";
    reproducir.setAttribute("aria-label", "Pausar");
    textoPaso.setAttribute("aria-live", "off");
    actualizarPaso();
    reproduccion = requestAnimationFrame(reproducirCuadro);
  });
  reiniciar.addEventListener("click", () => {
    pausar();
    progreso = 0;
    actualizarPaso();
  });
  avance.addEventListener("input", () => {
    pausar();
    progreso = Number(avance.value);
    actualizarPaso();
  });
  ampliar.addEventListener("click", () => {
    dialogo.append(contenidoGps);
    dialogo.showModal();
    cerrar.focus();
  });
  cerrar.addEventListener("click", () => dialogo.close());
  dialogo.addEventListener("close", () => {
    mapa.prepend(contenidoGps);
    ampliar.focus();
  });
  canvas.addEventListener("keydown", (e) => {
    const pasos = { ArrowLeft: [36, 0], ArrowRight: [-36, 0], ArrowUp: [0, 36], ArrowDown: [0, -36] };
    if (!pasos[e.key]) return;
    e.preventDefault();
    desplazamientoX += pasos[e.key][0];
    desplazamientoY += pasos[e.key][1];
    programarDibujo();
  });
  function punto(e) {
    const caja = canvas.getBoundingClientRect();
    return [(e.clientX - caja.left) * 720 / caja.width, (e.clientY - caja.top) * 470 / caja.height];
  }
  canvas.addEventListener("pointerdown", (e) => {
    if (!e.isPrimary || e.button !== 0) return;
    const [x, y] = punto(e);
    arrastre = { id: e.pointerId, x, y, movio: false };
    canvas.setPointerCapture(e.pointerId);
  });
  canvas.addEventListener("pointermove", (e) => {
    if (!arrastre || arrastre.id !== e.pointerId) return;
    const [x, y] = punto(e);
    const dx = x - arrastre.x, dy = y - arrastre.y;
    if (!arrastre.movio && Math.hypot(dx, dy) < 6) return;
    desplazamientoX += dx;
    desplazamientoY += dy;
    arrastre = { id: e.pointerId, x, y, movio: true };
    programarDibujo();
  });
  canvas.addEventListener("lostpointercapture", () => { arrastre = undefined; });
  actualizarPaso();
  reencuadrar();
  return mapa;
}

const estadosGps = {
  movimiento: "Mayormente en movimiento",
  detenido: "Mayormente detenido o lento",
  mixto: "Actividad variable",
  desconocido: "Datos insuficientes",
};
const segundosDia = 86400;
const intervaloRuta = 15 * 60;
const estadosMinutos = (n) => n >= 60 ? Math.floor(n / 60) + " h " + n % 60 + " min" : n + " min";

function horaGps(segundos) {
  return [Math.floor(segundos / 3600), Math.floor(segundos / 60) % 60]
    .map((n) => String(n).padStart(2, "0")).join(":");
}

function textoFranjaRuta(inicio) {
  return horaGps(inicio) + "–" + horaGps(inicio + intervaloRuta) + " aprox.";
}

function horariosActividadGps(periodos) {
  const seccion = el("section", undefined, "gps-horarios");
  const filtros = el("div", undefined, "gps-horarios-filtros");
  const partes = [
    ["Día completo", 0, segundosDia],
    ["Madrugada · 00:00–06:00", 0, 21600],
    ["Mañana · 06:00–12:00", 21600, 43200],
    ["Tarde · 12:00–18:00", 43200, 64800],
    ["Noche · 18:00–24:00", 64800, 86400],
  ];
  const labelParte = el("label", "Parte del día");
  const parte = el("select");
  partes.forEach(([nombre], i) => { const o = el("option", nombre); o.value = i; parte.append(o); });
  labelParte.append(parte);
  const labelEstado = el("label", "Actividad");
  const estado = el("select");
  estado.append(el("option", "Todas"));
  estado.options[0].value = "";
  for (const [valor, nombre] of Object.entries(estadosGps)) {
    const o = el("option", nombre);
    o.value = valor;
    estado.append(o);
  }
  labelEstado.append(estado);
  filtros.append(labelParte, labelEstado);
  const tabla = el("table");
  const cabecera = el("thead");
  const titulos = el("tr");
  for (const titulo of ["Actividad", "Desde", "Hasta"]) {
    const th = el("th", titulo);
    th.scope = "col";
    titulos.append(th);
  }
  cabecera.append(titulos);
  const cuerpo = el("tbody");
  tabla.append(cabecera, cuerpo);
  const cuenta = el("p", undefined, "gps-horarios-cuenta");
  cuenta.setAttribute("role", "status");
  const mas = el("button", "Mostrar más periodos", "secondary");
  mas.type = "button";
  let limite = 8;
  function actualizar() {
    const [, inicio, fin] = partes[Number(parte.value)];
    const visibles = periodos.filter((p) => (!estado.value || estado.value === p.estado) && p.inicio < fin && p.fin > inicio);
    cuerpo.replaceChildren(...visibles.slice(0, limite).map((p) => {
      const fila = el("tr");
      const etiqueta = el("span", estadosGps[p.estado], "gps-horarios-estado");
      const punto = el("span", undefined, "gps-marca gps-" + p.estado);
      punto.setAttribute("aria-hidden", "true");
      etiqueta.prepend(punto);
      const actividad = el("td");
      actividad.append(etiqueta);
      fila.append(actividad, el("td", horaGps(p.inicio)), el("td", horaGps(p.fin)));
      return fila;
    }));
    tabla.hidden = !visibles.length;
    cuenta.textContent = visibles.length > limite ? "Mostrando " + limite + " de " + visibles.length + " periodos."
      : visibles.length ? "" : "No hay periodos con esa actividad en la franja elegida.";
    mas.hidden = visibles.length <= limite;
  }
  for (const filtro of [parte, estado]) filtro.addEventListener("change", () => { limite = 8; actualizar(); });
  mas.addEventListener("click", () => { limite += 8; actualizar(); });
  seccion.append(el("h3", "Horarios resumidos"), filtros,
    el("p", "Hora de Lima. Cada fila reúne los bloques consecutivos con el mismo tipo de actividad."),
    tabla, cuenta, mas);
  actualizar();
  return seccion;
}

function actividadGps(periodos) {
  const seccion = el("section", undefined, "gps-actividad");
  const totales = { movimiento: 0, detenido: 0, mixto: 0, desconocido: 0 };
  for (const periodo of periodos) totales[periodo.estado] += periodo.fin - periodo.inicio;
  const leyenda = el("ul", undefined, "gps-leyenda");
  for (const [clase, descripcion] of Object.entries(estadosGps)) {
    const item = el("li");
    const marca = el("span", undefined, "gps-marca gps-" + clase);
    marca.setAttribute("aria-hidden", "true");
    item.append(marca, el("span", descripcion), el("strong", estadosMinutos(Math.round(totales[clase] / 60))));
    leyenda.append(item);
  }
  const grafico = el("div", undefined, "gps-dia-barra");
  grafico.setAttribute("role", "img");
  grafico.setAttribute("aria-label", "Actividad del vehículo a lo largo del día");
  for (const tramo of periodos) {
    const segmento = el("span", undefined, "gps-dia-segmento gps-" + tramo.estado);
    segmento.style.flexBasis = (tramo.fin - tramo.inicio) / segundosDia * 100 + "%";
    segmento.title = horaGps(tramo.inicio) + "–" + horaGps(tramo.fin) + " · " + estadosGps[tramo.estado];
    grafico.append(segmento);
  }
  const marcador = el("span", undefined, "gps-dia-marcador");
  marcador.setAttribute("aria-hidden", "true");
  marcador.hidden = true;
  grafico.append(marcador);
  const horas = el("div", undefined, "gps-dia-horas");
  horas.append(...["00:00", "06:00", "12:00", "18:00", "24:00"].map((hora) => el("span", hora)));
  const calculo = el("details", undefined, "gps-calculo");
  const distritoActual = el("p", undefined, "gps-dia-distrito");
  distritoActual.hidden = true;
  calculo.append(el("summary", "Cómo se resume la actividad"),
    el("p", "Se agrupa en bloques de 5 minutos. Azul o marrón indican que ese estado ocupó al menos 4 minutos. Morado indica actividad variable. Gris indica datos insuficientes."),
    el("p", "El movimiento se estima con la velocidad registrada: más de 5 km/h es movimiento y hasta 5 km/h es velocidad baja o detención."));
  seccion.append(el("h3", "Actividad del día"), grafico, horas, distritoActual, leyenda,
    el("p", "La línea muestra qué actividad predominó a lo largo del día."),
    calculo, horariosActividadGps(periodos));
  return {
    seccion,
    marcar(posicion, distrito, hora) {
      marcador.hidden = false;
      marcador.style.left = (posicion / segundosDia * 100) + "%";
      distritoActual.hidden = false;
      const etiqueta = distrito + " · " + textoFranjaRuta(hora) + " · Hora de Lima";
      if (distritoActual.textContent !== etiqueta) distritoActual.textContent = etiqueta;
    },
  };
}

function seccionGps(cliente, sufijo = "contrato") {
  const panel = el("section", undefined, "gps-panel");
  const boton = el("button", "Ver mapa GPS", "secondary");
  boton.type = "button";
  boton.setAttribute("aria-expanded", "false");
  const contenido = el("div", undefined, "gps-detalle");
  contenido.id = "gps-detalle-" + sufijo;
  contenido.hidden = true;
  boton.setAttribute("aria-controls", contenido.id);
  const aviso = el("p");
  aviso.setAttribute("role", "status");
  const rango = state.gps_rango;
  const control = el("label", "Día del recorrido", "gps-fecha");
  const dias = el("select");
  for (const fecha = new Date(rango.desde + "T00:00:00Z"); fecha.toISOString().slice(0, 10) <= rango.hasta;
    fecha.setUTCDate(fecha.getUTCDate() + 1)) {
    const valor = fecha.toISOString().slice(0, 10);
    const opcion = el("option", textoFechaGps(valor));
    opcion.value = valor;
    dias.append(opcion);
  }
  dias.value = rango.inicial;
  control.append(dias);
  const periodo = el("p", dias.options.length + " días para consultar · " + textoFechaGps(rango.desde, fechaGpsBreve)
    + " al " + textoFechaGps(rango.hasta, fechaGpsBreve) + " · Hora de Lima", "gps-ventana");
  const resultado = el("div");
  contenido.append(control, periodo, resultado);
  panel.append(el("h3", "Actividad GPS"), boton, aviso, contenido);
  async function cargar() {
    resultado.replaceChildren();
    resultado.setAttribute("aria-busy", "true");
    dias.disabled = true;
    aviso.textContent = "Consultando Millennium…";
    try {
      const gps = await api("/api/gps", { cliente, fecha: dias.value });
      const actividad = gps.registros ? actividadGps(gps.periodos) : null;
      if (gps.distritos.length) {
        geografiaGps ||= await api("/lima-callao.geojson");
        resultado.append(mapaGps(geografiaGps, gps, sufijo, actividad));
      } else {
        const mensaje = gps.registros
          ? "Hay actividad GPS para este día, pero faltan posiciones suficientes en Lima y Callao para dibujar el mapa."
          : "Millennium no devolvió registros para este día.";
        resultado.append(el("p", mensaje));
        if (actividad) resultado.append(actividad.seccion);
      }
      aviso.textContent = "";
    } catch (e) {
      aviso.textContent = e.message;
      const reintentar = el("button", "Volver a consultar", "secondary");
      reintentar.type = "button";
      reintentar.addEventListener("click", cargar);
      resultado.replaceChildren(reintentar);
    } finally {
      resultado.setAttribute("aria-busy", "false");
      dias.disabled = false;
    }
  }
  dias.addEventListener("change", cargar);
  boton.addEventListener("click", () => {
    contenido.hidden = !contenido.hidden;
    boton.setAttribute("aria-expanded", String(!contenido.hidden));
    boton.textContent = contenido.hidden ? "Ver mapa GPS" : "Ocultar GPS";
    if (!contenido.hidden && !resultado.hasChildNodes() && !dias.disabled) cargar();
  });
  return panel;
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
  );
  if (c.cuotas) {
    if (state.gps_rango) d.append(seccionGps(id));
    d.append(el("h3", state.modo === "Demo sintética" ? "Cuotas de ejemplo" : "Cuotas de la entrega"));
    if (c.cuotas.length === 0) {
      d.append(el("p", "Este contrato no tiene cuotas en el segundo entregable."));
    } else {
      const cuotas = el("ul");
      for (const cuota of c.cuotas) {
        cuotas.append(el("li", `Cuota ${cuota.n_cuota} · ${cuota.fecha_esperada} · ${pct(cuota.probabilidad)} de riesgo`));
      }
      d.append(cuotas);
    }
  }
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
      ["pagos", "Solo pagos"],
      ["regla_sencilla", "Regla sencilla"],
    ]) {
      const r = el("tr"),
        a = m[key];
      if (!a) continue;
      [name, pct(a.recall20), pct(a.precision20), a.brier?.toFixed(3) ?? "—"].forEach(
        (x) => r.append(el("td", x)),
      );
      body.append(r);
    }
    table.append(body);
    box.append(
      table,
      el(
        "p",
        "Modelo en uso: solo historial de pagos.",
      ),
    );
    host.append(box);
  }
}
const vistas = {
  cuotas: ["Cuotas por revisar", "Encuentra una cuota y revisa su riesgo antes del vencimiento."],
  casos: ["Contratos por revisar", "Riesgo estimado con el historial de pagos al 1 de noviembre de 2026."],
  validacion: ["Validación del modelo", "Consulta los resultados de la prueba histórica."],
  reglas: ["Cortes y reglas", "Consulta las fechas y los criterios de la entrega."],
};
const botonesVista = document.querySelectorAll("[data-view]");
for (const boton of botonesVista) {
  boton.addEventListener("click", () => {
    const vista = boton.dataset.view;
    for (const panel of document.querySelectorAll(".view")) panel.hidden = panel.id !== vista;
    for (const enlace of botonesVista) {
      enlace.classList.toggle("nav-active", enlace === boton);
      if (enlace === boton) enlace.setAttribute("aria-current", "page");
      else enlace.removeAttribute("aria-current");
    }
    $("#vista-titulo").textContent = vistas[vista][0];
    $("#vista-descripcion").textContent = vistas[vista][1];
    $("#guia-cuota").hidden = vista !== "cuotas";
    $("#resumen-cartera").hidden = !["cuotas", "casos"].includes(vista);
  });
}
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
      el("p", "Comprobar contexto y saldo antes del contacto."),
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
    iniciarCuotas(d);
    renderList();
    renderMetrics();
    if (d.alertas.length) select(d.alertas[0].codigo_cliente);
  })
  .catch((e) => error(e.message));
