// Intervalos semiabiertos [inicio, fin). Los bordes se comparan solo en parejas 1:1.
import fs from 'node:fs';
import { pathToFileURL } from 'node:url';
import { Segmentador } from '../web/segmentador.js';

const solape = (a, b) => Math.max(0, Math.min(a.fin, b.fin) - Math.max(a.inicio, b.inicio));
function resumen(xs) {
  if (!xs.length) return { n: 0, sesgo: null, error_absoluto_medio: null, mediana_absoluta: null };
  const abs = xs.map(Math.abs).sort((a, b) => a - b);
  const mitad = Math.floor(abs.length / 2);
  return { n: xs.length, sesgo: xs.reduce((a, b) => a + b, 0) / xs.length,
    error_absoluto_medio: abs.reduce((a, b) => a + b, 0) / abs.length,
    mediana_absoluta: abs.length % 2 ? abs[mitad] : (abs[mitad - 1] + abs[mitad]) / 2 };
}
export function medirIntervalos(reales, eventos) {
  const cruces = eventos.map(e => reales.map((r, i) => solape(r, e) > 0 ? i : -1).filter(i => i >= 0));
  const porSena = reales.map((_, i) => cruces.flatMap((c, k) => c.includes(i) ? [k] : []));
  const inicio = [], fin = [];
  porSena.forEach((es, i) => {
    if (es.length === 1 && cruces[es[0]].length === 1) {
      inicio.push(eventos[es[0]].inicio - reales[i].inicio);
      fin.push(eventos[es[0]].fin - reales[i].fin);
    }
  });
  return { senas: reales.length, eventos: eventos.length,
    senas_con_solape: porSena.filter(e => e.length).length,
    parejas_uno_a_uno: inicio.length,
    senas_omitidas: porSena.filter(e => !e.length).length,
    senas_con_varios_cortes: porSena.filter(e => e.length > 1).length,
    eventos_que_fusionan_senas: cruces.filter(c => c.length > 1).length,
    eventos_sin_sena: cruces.filter(c => !c.length).length,
    error_inicio: resumen(inicio), error_fin: resumen(fin) };
}
export function simular(clips, regla) {
  const segmentador = new Segmentador(regla);
  const reales = [], eventos = [];
  let i = 0, forzados = 0;
  for (const { alturas } of clips) {
    reales.push({ inicio: i + 15, fin: i + 15 + alturas.length });
    for (const ys of [...Array(15).fill(alturas[0]), ...alturas, ...Array(15).fill(alturas.at(-1))]) {
      const e = segmentador.agregar({ manos: ys.map(y => y === null ? null : [[0, y, 0]]), i },
        { centro: [0, 0], escala: 1 });
      i++;
      if (e) {
        eventos.push({ inicio: e[0].i, fin: e.at(-1).i + 1 });
        forzados += Number(segmentador.cortadaPorTiempo);
      }
    }
  }
  return { ...medirIntervalos(reales, eventos), cortes_por_limite: forzados,
    sena_abierta_al_final: segmentador.enSena };
}

const REGLA_ANTERIOR = { subir: 1.1, subirEnUnCuadro: 0.5, cuadrosFuertes: 1,
  cuadrosParaTerminar: 4, bajar: 1.25 };

// Cuadrícula pequeña alrededor de la regla anterior. Se elige solamente con 01–04.
// Mantener bajar > subir conserva la histéresis del detector.
const CANDIDATAS = [1.1, 1.2].flatMap(subir => [0.5, 0.6].flatMap(subirEnUnCuadro =>
  [4, 5].flatMap(cuadrosParaTerminar => [1.15, 1.25].filter(bajar => bajar > subir)
    .map(bajar => ({ subir, subirEnUnCuadro, cuadrosFuertes: 1,
      cuadrosParaTerminar, bajar })))));

const costoEstructural = m => m.senas_omitidas + m.senas_con_varios_cortes
  + 2 * m.eventos_que_fusionan_senas;

function simularPersonas(clips, regla) {
  const porPersona = Object.fromEntries([...new Set(clips.map(c => c.persona))].sort()
    .map(persona => [persona, simular(clips.filter(c => c.persona === persona), regla)]));
  const suma = campo => Object.values(porPersona).reduce((total, m) => total + m[campo], 0);
  const maxMediana = borde => Math.max(...Object.values(porPersona)
    .map(m => m[borde].mediana_absoluta ?? 0));
  return { senas: suma('senas'), eventos: suma('eventos'),
    parejas_uno_a_uno: suma('parejas_uno_a_uno'), senas_omitidas: suma('senas_omitidas'),
    senas_con_varios_cortes: suma('senas_con_varios_cortes'),
    eventos_que_fusionan_senas: suma('eventos_que_fusionan_senas'),
    eventos_sin_sena: suma('eventos_sin_sena'), cortes_por_limite: suma('cortes_por_limite'),
    mediana_inicio_maxima_por_persona: maxMediana('error_inicio'),
    mediana_fin_maxima_por_persona: maxMediana('error_fin'), por_persona: porPersona };
}

export function seleccionarRegla(clips) {
  const seleccion = clips.filter(c => ['01', '02', '03', '04'].includes(c.persona));
  const comprobacion = clips.filter(c => ['05', '06'].includes(c.persona));
  const candidatas = CANDIDATAS.map(regla => {
    const metricas = simularPersonas(seleccion, regla);
    return { regla, costo_estructural: costoEstructural(metricas), metricas };
  }).sort((a, b) => a.costo_estructural - b.costo_estructural
    || (a.metricas.mediana_inicio_maxima_por_persona + a.metricas.mediana_fin_maxima_por_persona)
      - (b.metricas.mediana_inicio_maxima_por_persona + b.metricas.mediana_fin_maxima_por_persona));
  const elegida = candidatas[0];
  const anterior = {
    seleccion: simularPersonas(seleccion, REGLA_ANTERIOR),
    comprobacion: simularPersonas(comprobacion, REGLA_ANTERIOR),
  };
  const nueva = {
    seleccion: elegida.metricas,
    comprobacion: simularPersonas(comprobacion, elegida.regla),
  };
  const aceptada = costoEstructural(nueva.seleccion) < costoEstructural(anterior.seleccion)
    && costoEstructural(nueva.comprobacion) < costoEstructural(anterior.comprobacion)
    && nueva.seleccion.eventos_que_fusionan_senas <= anterior.seleccion.eventos_que_fusionan_senas
    && nueva.comprobacion.eventos_que_fusionan_senas <= anterior.comprobacion.eventos_que_fusionan_senas
    && nueva.seleccion.mediana_inicio_maxima_por_persona <= anterior.seleccion.mediana_inicio_maxima_por_persona
    && nueva.seleccion.mediana_fin_maxima_por_persona <= anterior.seleccion.mediana_fin_maxima_por_persona
    && nueva.comprobacion.mediana_inicio_maxima_por_persona <= anterior.comprobacion.mediana_inicio_maxima_por_persona
    && nueva.comprobacion.mediana_fin_maxima_por_persona <= anterior.comprobacion.mediana_fin_maxima_por_persona;
  return { criterio: 'Minimizar omisiones + fragmentaciones + 2 × fusiones en 01–04. Aceptar solo si el costo también baja en 05–06, no aumentan las fusiones y no empeora la mediana absoluta de los bordes.',
    regla_anterior: REGLA_ANTERIOR, regla_elegida: elegida.regla, aceptada,
    candidatas, anterior, nueva };
}

export function diagnosticar(clips) {
  if (!clips.length || clips.some(c => !['01','02','03','04','05','06'].includes(c.persona) || !c.alturas.length)) {
    throw new Error('se requieren clips no vacíos de personas 01–06');
  }
  const seleccion = seleccionarRegla(clips);
  const reglas = { anterior: REGLA_ANTERIOR, nueva: seleccion.regla_elegida };
  return { protocolo: 'Flujo continuo por persona, sin reiniciar entre señas; 15 copias del primer y último cuadro como pausa artificial (no garantiza manos abajo). Puntos extraídos y marco fijo, sin reconocimiento ni medición de FPS. Todas las personas ya fueron utilizadas: diagnóstico exploratorio.',
    bordes: 'Bordes de referencia: límites del clip original, no anotaciones del movimiento. Solo parejas 1:1. Sesgo positivo significa corte tardío; error absoluto en cuadros. Un evento fusionado puede cubrir varias señas y no cuenta como corte correcto.',
    orden: 'El orden de clips en el NPZ; los resultados dependen del orden y del reposo artificial.',
    seleccion,
    por_persona: Object.fromEntries([...new Set(clips.map(c => c.persona))].sort().map(p => [p,
      Object.fromEntries(Object.entries(reglas).map(([nombre, regla]) => [nombre, simular(clips.filter(c => c.persona === p), regla)]))])) };
}
if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
  console.log(JSON.stringify(diagnosticar(JSON.parse(fs.readFileSync(0, 'utf8')))));
}
