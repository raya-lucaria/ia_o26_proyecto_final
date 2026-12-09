// Marcas humanas: mismo reloj monotónico que los cuadros, sin inferir límites.
export function siguienteMarca(intento) {
  const n = intento.marcasObservador?.length ?? 0;
  return n < intento.esperadas.length * 2
    ? { indice: Math.floor(n / 2), glosa: intento.esperadas[Math.floor(n / 2)], tipo: n % 2 ? "fin" : "inicio" } : null;
}

export function crearMarca(intento, t) {
  if (!intento.cuadros?.length) throw Error("Espera a que haya cuadros antes de marcar.");
  const siguiente = siguienteMarca(intento);
  if (!siguiente) throw Error("Ya están marcadas todas las señas de este intento.");
  const anterior = intento.marcasObservador?.at(-1)?.t ?? intento.cuadros[0].t;
  if (!Number.isFinite(t) || t <= anterior) throw Error("La marca debe tener un tiempo posterior al inicio y a la marca anterior.");
  return { ...siguiente, t };
}

export function revisarMarcas(intento) {
  const marcas = intento.marcasObservador ?? [];
  if (!Array.isArray(marcas)) return { completa: false, problemas: ["marcas_invalidas"] };
  const problemas = [];
  const primero = intento.cuadros?.[0]?.t, ultimo = intento.cuadros?.at(-1)?.t;
  if (!marcas.length) problemas.push("sin_limites_observados");
  else if (marcas.length !== intento.esperadas.length * 2) problemas.push("marcas_incompletas");
  let anterior = -Infinity;
  for (const [n, marca] of marcas.entries()) {
    if (!marca || marca.indice !== Math.floor(n / 2) || marca.glosa !== intento.esperadas[Math.floor(n / 2)]
        || marca.tipo !== (n % 2 ? "fin" : "inicio") || !Number.isFinite(marca.t)
        || marca.t <= anterior || marca.t < primero || marca.t > ultimo) problemas.push("marca_fuera_de_orden_o_captura");
    anterior = marca?.t;
  }
  const declarada = intento.observacion?.tipo === "observador_presencial"
    && /^[a-zA-Z0-9_-]+$/.test(intento.observacion.alias ?? "");
  if (marcas.length && !declarada) problemas.push("observador_no_declarado");
  return { completa: problemas.length === 0, problemas: [...new Set(problemas)] };
}

export function anularMarca(intento, t) {
  const marca = intento.marcasObservador?.at(-1);
  if (!marca) throw Error("No hay una marca para anular.");
  if (!Number.isFinite(t) || t < marca.t) throw Error("Tiempo de anulación inválido.");
  intento.marcasAnuladas ??= [];
  intento.marcasAnuladas.push({ marca: intento.marcasObservador.pop(), anuladaEn: t });
}
