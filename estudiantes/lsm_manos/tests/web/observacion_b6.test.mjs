import { test } from "node:test";
import assert from "node:assert/strict";
import { anularMarca, crearMarca, siguienteMarca, revisarMarcas } from "../../web/observacion_b6.js";
import { revisarCaptura } from "../../herramientas/revisar_captura_b6.mjs";
const intento = () => ({ esperadas: ["COMER", "DORMIR"], aspecto: 1,
  observacion: { tipo: "observador_presencial", alias: "obs1" }, marcasObservador: [],
  cuadros: Array.from({ length: 101 }, (_, n) => ({ t: n * 100, cuerpo: null, manos: [null, null] })) });

test("las marcas siguen ambas glosas y distinguen el fin del inicio sin alterar cuadros", () => {
  const i = intento(), originales = structuredClone(i.cuadros);
  for (const t of [2100, 3100, 4100, 5100]) i.marcasObservador.push(crearMarca(i, t));
  assert.deepEqual(i.marcasObservador.map((m) => [m.glosa, m.tipo]), [["COMER", "inicio"], ["COMER", "fin"], ["DORMIR", "inicio"], ["DORMIR", "fin"]]);
  assert.equal(siguienteMarca(i), null);
  assert.throws(() => crearMarca(i, 6100), /todas/);
  assert.equal(revisarMarcas(i).completa, true);
  assert.deepEqual(i.cuadros, originales);
});
test("no inventa observación en archivos antiguos y detecta marcas incompletas o fuera de captura", () => {
  const i = intento(); delete i.observacion;
  assert.deepEqual(revisarMarcas(i).problemas, ["sin_limites_observados"]);
  i.marcasObservador.push(crearMarca(i, 2100));
  assert.ok(revisarMarcas(i).problemas.includes("observador_no_declarado"));
  assert.ok(revisarMarcas(i).problemas.includes("marcas_incompletas"));
  assert.throws(() => crearMarca(i, 2100), /posterior/);
  i.marcasObservador[0].t = 12000;
  assert.ok(revisarMarcas(i).problemas.includes("marca_fuera_de_orden_o_captura"));
  assert.throws(() => crearMarca({ ...i, cuadros: [] }, 13000), /cuadros/);
});
test("los avisos de margen y ritmo no descartan intentos ni necesitan un modelo", () => {
  const i = intento();
  for (const t of [500, 3100, 4100, 9500]) i.marcasObservador.push(crearMarca(i, t));
  i.cuadros.splice(20, 5);
  const s = { tipo: "captura_b6", version: 1, alias: "p1", intentos: [i] }, copia = structuredClone(s);
  const [r] = revisarCaptura(s);
  assert.equal(r.reproducible, true);
  for (const a of ["huecos_mayores_250ms", "margen_inicial_menor_2s", "margen_final_menor_2s"]) assert.ok(r.avisos.includes(a));
  assert.deepEqual(s, copia);
  i.cuadros[1].t = i.cuadros[0].t;
  assert.deepEqual(revisarCaptura(s)[0].errores, ["reloj_invalido"]);
  s.alias = "p4"; assert.throws(() => revisarCaptura(s), /reservada/);
});

test("anular conserva la evidencia original y permite corregir sin cambiar los puntos", () => {
  const i = intento(), puntos = structuredClone(i.cuadros);
  i.marcasObservador.push(crearMarca(i, 2100), { indice: 0, glosa: "COMER", tipo: "fin", t: 2200 });
  const original = structuredClone(i.marcasObservador[1]);
  anularMarca(i, 2300);
  assert.deepEqual(i.marcasAnuladas, [{ marca: original, anuladaEn: 2300 }]);
  assert.equal(siguienteMarca(i).tipo, "fin");
  i.marcasObservador.push(crearMarca(i, 3100));
  assert.equal(i.marcasObservador.at(-1).t, 3100);
  assert.deepEqual(i.cuadros, puntos);
});
