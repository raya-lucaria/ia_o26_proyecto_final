// Medidas del cuerpo del avatar, en un solo lugar y sin three.js. avatar.js dibuja con ellas
// (crearCabeza, el torso, las falanges, el brazo, el cuello y el pantalón), senalar.js las usa para saber
// dónde está la piel al tocar y colision.js (N18) para que nada se atraviese. Antes había una copia en cada archivo y nada las
// mantenía iguales: si alguien agrandaba la oreja dibujada, el dedo entraba en ella sin que nada
// lo notara (revisión de N17).

// Radio de cada dedo en fracciones de la palma, en su base y en la punta (pulgar a
// meñique). Entre las dos el dedo se afina igual en cada falange (FINO).
export const RADIO_DEDO = [[0.13, 0.085], [0.105, 0.072], [0.108, 0.074], [0.1, 0.07], [0.088, 0.062]];
export const FINO = 0.88;
// Medio grosor de la palma en largos de palma (el radio z de los volúmenes de la palma).
export const MEDIO_GROSOR_PALMA = 0.13;

// Torso como sólido de revolución: perfil (radio, altura) en metros para un ancho de hombros de
// 0.36 m, aplanado de frente a atrás. La camisa se ciñe en la cintura; arriba cierra en el cuello.
export const PERFIL_TORSO = [
  [0.0, -0.5], [0.148, -0.5], [0.15, -0.47], [0.137, -0.36], [0.132, -0.28], [0.148, -0.16],
  [0.165, -0.06], [0.17, 0.0], [0.15, 0.035], [0.09, 0.06], [0.055, 0.07], [0.0, 0.07],
];
export const APLANADO_TORSO = 0.62;
// Pantalón, igual que el torso: sigue más abajo de lo que se ve (el encuadre es de la cintura para arriba).
export const PERFIL_PANTALON = [[0.0, -1.0], [0.145, -1.0], [0.145, -0.55], [0.14, -0.46], [0.0, -0.46]];

// Brazo y cuello (metros con hombros de 0.36 m; se escalan con k). La articulación del hombro va
// `adentroHombro` hacia el centro (el hombro redondea el torso) y su esfera, `bajaHombro` más abajo. El
// antebrazo se afina de `antebrazo` junto al codo a `muneca` en la muñeca y la manga llega a `largoPuno` del
// antebrazo. El cuello va de `baseCuello` (desde el centro de los hombros) a `arribaCuello` radios de la cabeza bajo
// su centro.
// N18 (ronda 3): la muñeca, de 5 cm de grueso como una de verdad (antes 7.2 cm, más ancha que la palma): con ella,
// dos manos que se tocan palma con palma o un puño sobre la palma ya no tienen que separarse 7 cm para que las
// muñecas no se atraviesen.
export const BRAZO = {
  hombro: 0.05, adentroHombro: 0.03, bajaHombro: 0.01, brazo: 0.048, codo: 0.046, antebrazo: 0.041, muneca: 0.025, puno: 0.043, largoPuno: 0.18,
};
export const CUELLO = { radio: 0.055, base: [0, 0.05, -0.01], arriba: 0.6 };

// Volúmenes de la palma, en el marco de la mano (x al índice, y a los dedos, z a la palma)
// y en largos de palma: el cuerpo de la palma, el talón junto a la muñeca, la eminencia
// tenar (bajo el pulgar) y la hipotenar (del lado del meñique).
export const VOLUMENES_PALMA = [
  { centro: [-0.04, 0.5, -0.01], radios: [0.3, 0.42, MEDIO_GROSOR_PALMA] },
  { centro: [-0.02, 0.12, 0.0], radios: [0.24, 0.16, MEDIO_GROSOR_PALMA] },
  { centro: [0.13, 0.36, 0.07], radios: [0.14, 0.24, 0.12] },
  { centro: [-0.2, 0.42, 0.05], radios: [0.1, 0.32, 0.1] },
];
// Grosor de los nudillos (cilindros entre los nudillos del índice al meñique), en largos de palma.
export const RADIO_NUDILLOS = 0.1;

// Piezas de la cabeza que se tocan, en el marco de la cabeza (x a la izquierda de la persona, y
// arriba, z adelante) y en radios de la cabeza: elipsoides con centro y radios. El cabello es un
// casquete de esfera (hasta `casquete`·π desde arriba) girado `giroX` radianes alrededor de x.
export const PIEZAS_CABEZA = {
  craneo: { centro: [0, 0, 0], radios: [0.86, 1.08, 0.95] },
  menton: { centro: [0, -0.42, 0.18], radios: [0.55, 0.5, 0.6] },
  nariz: { centro: [0, -0.1, 0.95], radios: [0.11, 0.16, 0.12] },
  oreja_izq: { centro: [0.84, -0.02, -0.02], radios: [0.12, 0.22, 0.14] },
  oreja_der: { centro: [-0.84, -0.02, -0.02], radios: [0.12, 0.22, 0.14] },
  cabello: { centro: [0, 0.06, -0.04], radios: [0.9, 1.1, 1.0], giroX: -0.35, casquete: 0.55 },
};

// El elipsoide único con que se sacaba la mano de la cara antes de N17 (el cráneo con la nariz).
// Solo se usa con OPCIONES_SENALAR.piezas = false, para comparar con lo de antes.
export const CARA_UNICA = [0.86, 1.08, 1.05];
