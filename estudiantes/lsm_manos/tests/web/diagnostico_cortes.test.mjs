import test from 'node:test';
import assert from 'node:assert/strict';
import { medirIntervalos, simular, diagnosticar, seleccionarRegla } from '../../herramientas/diagnostico_cortes.mjs';

test('bordes firmados y error absoluto de parejas únicas', () => {
  const m = medirIntervalos([{inicio:10,fin:20},{inicio:30,fin:40}],
    [{inicio:8,fin:23},{inicio:32,fin:39}]);
  assert.equal(m.parejas_uno_a_uno, 2);
  assert.equal(m.error_inicio.sesgo, 0);
  assert.equal(m.error_inicio.error_absoluto_medio, 2);
  assert.equal(m.error_fin.sesgo, 1);
  assert.equal(m.error_fin.mediana_absoluta, 2);
});
test('separa fusiones, duplicados, omisiones y eventos fuera de clips', () => {
  const m = medirIntervalos([{inicio:10,fin:20},{inicio:30,fin:40},{inicio:50,fin:60},{inicio:70,fin:80}],
    [{inicio:10,fin:40},{inicio:50,fin:54},{inicio:56,fin:60},{inicio:80,fin:90}]);
  assert.equal(m.eventos_que_fusionan_senas, 1);
  assert.equal(m.senas_con_varios_cortes, 1);
  assert.equal(m.senas_omitidas, 1);
  assert.equal(m.eventos_sin_sena, 1);
  assert.equal(m.parejas_uno_a_uno, 0);
  assert.equal(m.error_inicio.sesgo, null);
});
test('conserva estado entre clips y detecta fusión sin reposo', () => {
  const arriba = Array.from({length:5}, () => [0,null]);
  const abajo = Array.from({length:5}, () => [2,null]);
  const m = simular([{alturas:arriba},{alturas:[...arriba,...abajo]}], {});
  assert.equal(m.eventos_que_fusionan_senas, 1);
  assert.equal(m.sena_abierta_al_final, false);
  assert.equal(simular([{alturas:arriba}], {}).sena_abierta_al_final, true);
});
test('rechaza datos vacíos y personas reservadas', () => {
  assert.throws(() => diagnosticar([]));
  for (const persona of ['07','08','09','10','11']) {
    assert.throws(() => diagnosticar([{persona,alturas:[[0,null]]}]));
  }
});

test('selecciona solo con 01–04 y reserva 05–06 para comprobar', () => {
  const clips = [];
  for (const persona of ['01','02','03','04','05','06']) {
    clips.push({persona, alturas: [[2,null],[0,null],[0,null],[2,null],[2,null],[2,null],[2,null],[2,null]]});
  }
  const r = seleccionarRegla(clips);
  assert.deepEqual(r.regla_elegida, {subir:1.1, subirEnUnCuadro:0.5,
    cuadrosFuertes:1, cuadrosParaTerminar:4, bajar:1.15});
  assert.equal(r.regla_anterior.bajar, 1.25);
  assert.ok(r.regla_elegida.bajar > r.regla_elegida.subir);
  assert.equal(r.anterior.seleccion.senas, 4);
  assert.equal(r.anterior.comprobacion.senas, 2);
});
