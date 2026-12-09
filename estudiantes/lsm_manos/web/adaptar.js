// Adapta la capa de salida de la GRU a quien está usando la página.
//
// Igual que en las letras (src/lsm/adaptar.py, experimento E8): las capas
// recurrentes quedan fijas y solo se reentrenan V y c con descenso de gradiente
// sobre los ejemplos que la persona confirmó. Con la representación fija el
// problema es convexo (regresión logística multinomial), así que 100 pasos con
// lote completo bastan y no hay riesgo de arruinar la red.

import { softmax } from "./gru.js";

export const ETA = 0.05;
export const PASOS = 100;

/**
 * ejemplos: [{ resumen, k }] (k = índice de la glosa correcta).
 * Devuelve { V, c } nuevos; el modelo original no cambia.
 *
 * Es descenso de gradiente común, pero hecho sobre los logits: cada paso cambia V en
 * −η Σ_e δ_e r_eᵀ y c en −η Σ_e δ_e, así que el logit de cada ejemplo f cambia en
 * −η Σ_e δ_e (r_e·r_f + 1). Con los productos r_e·r_f calculados una vez, un paso cuesta
 * m²K en vez de mKD (el ensamble de la página tiene D = 3210), y V se arma al final.
 */
export function adaptarSalida(modelo, ejemplos, { eta = ETA, pasos = PASOS } = {}) {
  const { V, c } = modelo.params;
  const m = ejemplos.length;
  const R = ejemplos.map((e) => e.resumen);
  const punto = (a, b) => a.reduce((s, v, j) => s + v * b[j], 0);
  const Z = R.map((r) => V.map((fila, i) => punto(fila, r) + c[i]));
  const G = R.map((a) => R.map((b) => punto(a, b) + 1));
  const A = R.map(() => new Array(c.length).fill(0)); // V = V₀ + Σ_e A_e r_eᵀ, c = c₀ + Σ_e A_e
  for (let paso = 0; m && paso < pasos; paso++) {
    // softmax con entropía cruzada: δ = (ŷ − y) / m
    const D = Z.map((z, e) => softmax(z).map((p, i) => (p - (i === ejemplos[e].k ? 1 : 0)) / m));
    D.forEach((d, e) => d.forEach((v, i) => { A[e][i] -= eta * v; }));
    Z.forEach((z, f) => D.forEach((d, e) => d.forEach((v, i) => { z[i] -= eta * G[e][f] * v; })));
  }
  return {
    V: V.map((fila, i) => fila.map((v, j) => A.reduce((s, a, e) => s + a[i] * R[e][j], v))),
    c: c.map((v, i) => A.reduce((s, a) => s + a[i], v)),
  };
}

/**
 * Los ejemplos que la persona ha dado (al practicar o al corregir) y el modelo adaptado
 * con ellos. Cada cambio vuelve a adaptar desde los parámetros originales, así quitar
 * un ejemplo deja la red exactamente como si nunca se hubiera dado. Cada ejemplo recuerda
 * de dónde vino («traducir» o «practica»), para que reiniciar la práctica no borre las
 * correcciones del modo de traducir (N11).
 */
export class Adaptacion {
  constructor(modelo) {
    this.modelo = modelo;
    this.original = { ...modelo.params };
    this.ejemplos = [];
  }

  /** Agrega { resumen, glosa } y devuelve el ejemplo (sirve para quitarlo después). */
  agregar(resumen, glosa, origen = "traducir") {
    const k = this.modelo.glosas.indexOf(glosa);
    if (k < 0) throw new Error(`la glosa ${glosa} no está en el modelo`);
    const ejemplo = { resumen, k, glosa, origen };
    this.ejemplos.push(ejemplo);
    this.aplicar();
    return ejemplo;
  }

  /**
   * Corrige otra vez la misma seña: quita su ejemplo anterior (si había) y agrega el nuevo,
   * en un solo paso. Sin esto, tocar una opción y luego otra dejaba dos ejemplos con la misma
   * seña y glosas distintas, que se contradicen al adaptar (N11).
   */
  reemplazar(anterior, resumen, glosa, origen = "traducir") {
    const k = this.modelo.glosas.indexOf(glosa);
    if (k < 0) throw new Error(`la glosa ${glosa} no está en el modelo`);
    const ejemplo = { resumen, k, glosa, origen };
    this.ejemplos = [...this.ejemplos.filter((e) => e !== anterior), ejemplo];
    this.aplicar();
    return ejemplo;
  }

  quitar(ejemplo) {
    this.ejemplos = this.ejemplos.filter((e) => e !== ejemplo);
    this.aplicar();
  }

  /** Sin argumento olvida todo; con `origen`, solo los ejemplos de ahí. */
  olvidar(origen = null) {
    this.ejemplos = origen === null ? [] : this.ejemplos.filter((e) => e.origen !== origen);
    this.aplicar();
  }

  aplicar() {
    this.modelo.params = { ...this.original, ...adaptarSalida({ params: this.original }, this.ejemplos) };
  }
}
