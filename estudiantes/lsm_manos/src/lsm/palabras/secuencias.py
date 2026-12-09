"""De los puntos crudos de una seña a la entrada de la red: T cuadros × D números.

La demo (web/secuencias.js) hace exactamente lo mismo; una prueba los compara.

1. Proporción: x (y la z de las manos) se multiplican por ancho/alto, como en
   las letras, para que todo quede en la escala de y.
2. Marco del cuerpo, medido en «anchos de hombro». En UAEMex (ropa negra
   sobre fondo negro) el detector de cuerpo a veces pone los hombros casi
   encimados: su ancho sale bimodal (≈0.29 real contra 0.01–0.07 falso). La
   palma, en cambio, sale estable. Por eso:
   - escala = mediana del largo de la palma ÷ 0.24 (en la persona 01, con
     hombros bien detectados, la palma mide 0.072 / 0.293 ≈ 0.24 hombros);
   - centro = mediana del punto medio de los hombros, solo en cuadros con un
     ancho de hombros plausible (0.6 a 1.6 veces la escala). Si la seña no
     tiene ninguno, el centro de respaldo (el de la persona en todas sus
     señas; en vivo, el último bueno) o, sin respaldo, una estimación con
     las manos (`centro_sin_cuerpo`).
3. Qué mano es de qué brazo: con el cuerpo mal detectado, la asignación por
   muñeca más cercana de extraer.py falla y revuelve las manos entre cuadros.
   Se rehace por seguimiento: cada seña empieza en reposo, con la mano del
   brazo izquierdo de la persona a la derecha de la imagen; después cada mano
   detectada va al brazo cuya última posición conocida queda más cerca (así
   aguanta cuando las manos se cruzan). Ver `seguir_manos`.
   N14 (en prueba, apagado: ASIGNACION = "continuidad"): MediaPipe a veces detecta dos veces la
   misma mano y el seguimiento hereda la copia, así que los brazos quedan intercambiados el resto
   de la seña. Con ASIGNACION = "hibrida", si la seña tiene hombros plausibles se deja cada mano en
   el brazo de la muñeca de la pose que le dio extraer.py y se quita la mano puesta en el brazo
   ajeno (`sin_mano_ajena`); sin hombros plausibles (UAEMex con ropa negra) sigue la continuidad.
   Cambia la entrada de la red: solo se enciende reentrenando (ver N14 en docs/REPARTO.md).
4. Mano dominante: es un rasgo de la persona, no de la seña, así que se
   decide por mayoría entre todas sus señas (en cada una, la mano que más se
   mueve). En la demo se va decidiendo con las señas que lleva la persona. Si
   es la izquierda, todo se espeja (x → −x y se intercambian las manos): así
   una persona zurda y una diestra producen la misma entrada.
5. Por cuadro y por mano (dominante primero): la muñeca en el marco del
   cuerpo (x, y), la forma de la mano igual que en las letras (60 números) y
   1 si la mano está presente. Huecos cortos se interpolan; una mano ausente
   vale 0 con presencia 0.
6. Se remuestrea en el tiempo a T cuadros con interpolación lineal.

Además, `con_geometria` agrega a cada momento la geometría de cada mano,
calculada de la forma: ángulos de flexión de los dedos y distancias entre
puntas. No dependen del giro, la escala ni la posición de la mano, que es
justo lo que cambia de una persona a otra (ver P8). Se calcula dentro del
modelo, después del aumento de datos, para que la geometría siga a la mano
aumentada.
"""

import numpy as np

from ..features import normalizar

T = 16
NARIZ = 0
HOMBRO_IZQ, HOMBRO_DER = 11, 12
MUNECA_IZQ, MUNECA_DER = 15, 16
POR_MANO = 2 + 60 + 1
D = 2 * POR_MANO
CANALES_NARIZ = 3  # N15: la nariz (x, y, creíble), al final de x cuando se pide (secuencia(..., nariz=True))
HUECO_MAXIMO = 3  # cuadros seguidos sin mano que todavía se interpolan
DEDOS = ((0, 1, 2, 3, 4), (0, 5, 6, 7, 8), (0, 9, 10, 11, 12), (0, 13, 14, 15, 16), (0, 17, 18, 19, 20))
PUNTAS = (4, 8, 12, 16, 20)
GEOMETRIA_POR_MANO = 15 + 10 + 5  # ángulos, distancias entre puntas, distancias punta-muñeca
D_CON_GEOMETRIA = D + 2 * GEOMETRIA_POR_MANO


def corregir_aspecto(cuerpo, manos, aspecto):
    cuerpo, manos = cuerpo.copy(), manos.copy()
    cuerpo[..., 0] *= aspecto
    manos[..., 0] *= aspecto
    manos[..., 2] *= aspecto
    return cuerpo, manos


PALMA_POR_HOMBRO = 0.24
HOMBROS_PLAUSIBLES = (0.6, 1.6)


def escala_de_palmas(manos):
    palmas = np.linalg.norm(manos[:, :, 9, :2] - manos[:, :, 0, :2], axis=-1)
    if not np.isfinite(palmas).any():
        return None
    return max(float(np.nanmedian(palmas)) / PALMA_POR_HOMBRO, 1e-3)


def centro_de_hombros(cuerpo, escala):
    """Mediana del punto medio de los hombros en cuadros con ancho plausible, o None."""
    hombros = cuerpo[:, [HOMBRO_IZQ, HOMBRO_DER], :2]
    ancho = np.linalg.norm(hombros[:, 0] - hombros[:, 1], axis=1)
    bajo, alto = HOMBROS_PLAUSIBLES
    buenos = np.isfinite(ancho) & (ancho >= bajo * escala) & (ancho <= alto * escala)
    if not buenos.any():
        return None
    return np.median(hombros[buenos].mean(axis=1), axis=0)


def centro_sin_cuerpo(manos, escala):
    """Supuesto burdo, solo para no perder la seña: el centro de los hombros
    queda 1.5 anchos arriba de la muñeca más baja (las manos en reposo)."""
    munecas = manos[:, :, 0, :2].reshape(-1, 2)
    munecas = munecas[~np.isnan(munecas).any(axis=1)]
    if len(munecas) == 0:
        return np.array([0.5, 0.5])
    return np.array([np.median(munecas[:, 0]), munecas[:, 1].max() - 1.5 * escala])


def marco_del_cuerpo(cuerpo, manos, centro_respaldo=None):
    """(centro x-y, escala) de la seña completa; ver el paso 2 del docstring."""
    escala = escala_de_palmas(manos) or 1.0
    centro = centro_de_hombros(cuerpo, escala)
    if centro is None:
        centro = centro_respaldo if centro_respaldo is not None else centro_sin_cuerpo(manos, escala)
    return np.asarray(centro, float), escala


def seguir_manos(manos, centro, escala):
    """Asignación por continuidad (paso 3): (F, 2) con, para cada brazo, el
    índice de la mano original que le toca, o −1. Antes de ver una mano, su
    «última posición» es su lugar de reposo."""
    ultima = np.array([[centro[0] + 0.8 * escala, centro[1] + 1.6 * escala],
                       [centro[0] - 0.8 * escala, centro[1] + 1.6 * escala]])
    origen = np.full((len(manos), 2), -1)
    for f in range(len(manos)):
        vistas = [i for i in (0, 1) if not np.isnan(manos[f, i, 0, 0])]
        if len(vistas) == 2:
            directo = sum(np.linalg.norm(manos[f, i, 0, :2] - ultima[i]) for i in (0, 1))
            cruzado = sum(np.linalg.norm(manos[f, 1 - i, 0, :2] - ultima[i]) for i in (0, 1))
            origen[f] = (0, 1) if directo <= cruzado else (1, 0)
        elif len(vistas) == 1:
            origen[f, int(np.argmin(np.linalg.norm(ultima - manos[f, vistas[0], 0, :2], axis=1)))] = vistas[0]
        for brazo in (0, 1):
            if origen[f, brazo] >= 0:
                ultima[brazo] = manos[f, origen[f, brazo], 0, :2]
    return origen


# N14: cómo se decide qué mano es de qué brazo. "continuidad" es lo de siempre (seguir_manos);
# "hibrida" usa la pose cuando hay hombros plausibles. Debe coincidir con web/secuencias.js y con
# el modelo exportado: no se cambia sin reentrenar.
ASIGNACION = "continuidad"
AJENA_FACTOR = 2.0  # la muñeca de la pose del propio brazo queda más de 2 veces más lejos que la del otro…
AJENA_MINIMO = 0.4  # …y a más de 0.4 anchos de hombro de la mano


def sin_mano_ajena(cuerpo, manos, escala, factor=AJENA_FACTOR, minimo=AJENA_MINIMO):
    """Copia de `manos` (F, 2, 21, k) sin las manos puestas en el brazo que no les toca según la
    pose: su muñeca queda mucho más cerca de la muñeca del OTRO brazo. Es la copia de una mano
    detectada dos veces, que extraer.py mandó al brazo libre. Dos manos juntas de verdad tienen
    cerca las dos muñecas de la pose y se quedan."""
    manos = manos.copy()
    for f in range(len(manos)):
        munecas = cuerpo[f, [MUNECA_IZQ, MUNECA_DER], :2]
        if not np.isfinite(munecas).all():
            continue
        for k in (0, 1):
            if not np.isfinite(manos[f, k, 0, 0]):
                continue
            w = manos[f, k, 0, :2]
            propia, ajena = np.linalg.norm(w - munecas[k]), np.linalg.norm(w - munecas[1 - k])
            if propia > factor * ajena and propia > minimo * escala:
                manos[f, k] = np.nan
    return manos


def asignar_manos(cuerpo, manos, centro, escala, asignacion=None):
    """(manos sin copias, origen) según ASIGNACION (ver el paso 3 del docstring)."""
    asignacion = asignacion or ASIGNACION
    if asignacion == "hibrida" and centro_de_hombros(cuerpo, escala) is not None:
        manos = sin_mano_ajena(cuerpo, manos, escala)
        origen = np.where(np.isfinite(manos[:, :, 0, 0]), np.arange(2)[None], -1)
        return manos, origen
    if asignacion not in ("continuidad", "hibrida"):
        raise ValueError(f"asignación desconocida: {asignacion}")
    return manos, seguir_manos(manos, centro, escala)


def reordenar(manos, origen):
    """Aplica la asignación de `seguir_manos` a cualquier arreglo (F, 2, …) de manos."""
    salida = np.full_like(manos, np.nan)
    for brazo in (0, 1):
        f = np.flatnonzero(origen[:, brazo] >= 0)
        salida[f, brazo] = manos[f, origen[f, brazo]]
    return salida


def preparar_sena(cuerpo, manos, aspecto, centro_respaldo=None, asignacion=None):
    """Proporción corregida, marco y manos asignadas a su brazo: (manos, centro, escala, origen)."""
    cuerpo, manos = corregir_aspecto(cuerpo, manos, aspecto)
    centro, escala = marco_del_cuerpo(cuerpo, manos, centro_respaldo)
    manos, origen = asignar_manos(cuerpo, manos, centro, escala, asignacion)
    return reordenar(manos, origen), centro, escala, origen


def movimiento(manos, i):
    """Recorrido total de la muñeca i (en unidades de imagen) más su presencia:
    una mano que casi nunca aparece no puede ser la dominante."""
    m = manos[:, i, 0, :2]
    presente = ~np.isnan(m[:, 0])
    if presente.sum() < 2:
        return presente.sum() * 1e-3
    pasos = np.diff(m[presente], axis=0)
    return float(np.linalg.norm(pasos, axis=1).sum()) + presente.mean() * 1e-3


def rellenar_huecos(x, presente):
    """Interpola linealmente huecos de hasta HUECO_MAXIMO cuadros, por columna."""
    x, presente = x.copy(), presente.copy()
    idx = np.flatnonzero(presente)
    for a, b in zip(idx[:-1], idx[1:]):
        if 1 < b - a <= HUECO_MAXIMO + 1:
            t = (np.arange(a + 1, b) - a) / (b - a)
            x[a + 1:b] = x[a] + t[:, None] * (x[b] - x[a])
            presente[a + 1:b] = True
    return x, presente


def mano_que_mas_se_mueve(manos):
    """0 (brazo izquierdo) o 1 (derecho) en una seña."""
    return int(movimiento(manos, 1) >= movimiento(manos, 0))


NARIZ_CREIBLE_Y = (-1.5, -0.2)  # la nariz, entre 0.2 y 1.5 anchos de hombro arriba de los hombros…
NARIZ_CREIBLE_X = 0.6  # …y a menos de 0.6 a un lado: en UAEMex MediaPipe a veces la pone en el pecho


def posicion_de_la_nariz(cuerpo, centro, escala, espejo):
    """N15: (x, y, creíble) de la nariz respecto al centro de los hombros, en anchos de hombro y con
    el mismo espejo que la muñeca (cuerpo ya corregido por la proporción). Solo cuentan los cuadros
    con hombros plausibles y la nariz en un lugar posible respecto a ellos; de esos, la mediana (la
    cabeza casi no se mueve). Sin ninguno, (0, 0, 0): en UAEMex pasa en la mayoría de las señas,
    porque MediaPipe ve el cuerpo en ~30 % de las fotos."""
    nariz, hi, hd = cuerpo[:, NARIZ, :2], cuerpo[:, HOMBRO_IZQ, :2], cuerpo[:, HOMBRO_DER, :2]
    ancho = np.linalg.norm(hi - hd, axis=1)
    bajo, alto = HOMBROS_PLAUSIBLES
    relativa = (nariz - (hi + hd) / 2) / escala
    creible = (np.isfinite(relativa).all(axis=1) & (ancho >= bajo * escala) & (ancho <= alto * escala)
               & (relativa[:, 1] >= NARIZ_CREIBLE_Y[0]) & (relativa[:, 1] <= NARIZ_CREIBLE_Y[1])
               & (np.abs(relativa[:, 0]) <= NARIZ_CREIBLE_X))
    if not creible.any():
        return np.zeros(3)
    posicion = (np.median(nariz[creible], axis=0) - centro) / escala
    if espejo:
        posicion[0] *= -1
    return np.array([*posicion, 1.0])


def cuadros(cuerpo, manos, aspecto, dominante=None, centro_respaldo=None, asignacion=None, nariz=False):
    """(F, D) sin remuestrear, más el lado dominante usado (0 izquierda, 1 derecha).
    Sin `dominante`, se usa la mano que más se mueve en esta seña.
    `centro_respaldo` va en coordenadas ya corregidas por la proporción.
    `asignacion`: "continuidad" o "hibrida"; sin ella, ASIGNACION (N14).
    Con `nariz` (N15), tres columnas más al final: la posición de la nariz y si es creíble
    (posicion_de_la_nariz), iguales en todos los cuadros."""
    cuerpo_corregido = corregir_aspecto(cuerpo, manos, aspecto)[0]
    manos, centro, escala, _ = preparar_sena(cuerpo, manos, aspecto, centro_respaldo, asignacion)
    if dominante is None:
        dominante = mano_que_mas_se_mueve(manos)
    espejo = dominante == 0
    F = len(manos)
    salida = np.zeros((F, D + CANALES_NARIZ * nariz))
    if nariz:
        salida[:, D:] = posicion_de_la_nariz(cuerpo_corregido, centro, escala, espejo)
    for posicion, brazo in enumerate((dominante, 1 - dominante)):
        mano = manos[:, brazo]
        presente = ~np.isnan(mano[:, 0, 0])
        bloque = np.zeros((F, POR_MANO))
        if presente.any():
            muneca = (mano[presente, 0, :2] - centro) / escala
            if espejo:
                muneca[:, 0] *= -1
            # La forma es la misma entrada que la red de letras: MediaPipe supone
            # imagen espejada, así que en un cuadro sin espejo etiqueta «Left» a la
            # mano derecha de la persona, y esa es la que las letras espejan.
            forma = np.delete(normalizar(mano[presente], brazo == 1), 0, axis=1).reshape(-1, 60)
            bloque[presente, :2] = muneca
            bloque[presente, 2:62] = forma
            bloque[presente, 62] = 1
            bloque, presente = rellenar_huecos(bloque, presente)
            bloque[~presente] = 0
        salida[:, posicion * POR_MANO:(posicion + 1) * POR_MANO] = bloque
    return salida, dominante


def remuestrear(x, t=T):
    """(F, D) → (t, D) por interpolación lineal en el tiempo."""
    if len(x) == 1:
        return np.repeat(x, t, axis=0)
    viejo = np.linspace(0, 1, len(x))
    nuevo = np.linspace(0, 1, t)
    return np.stack([np.interp(nuevo, viejo, x[:, j]) for j in range(x.shape[1])], axis=1)


def secuencia(cuerpo, manos, aspecto, dominante=None, t=T, centro_respaldo=None, asignacion=None, nariz=False):
    """La entrada de la red para una seña: (t, D), o (t, D + CANALES_NARIZ) con `nariz`."""
    return remuestrear(cuadros(cuerpo, manos, aspecto, dominante, centro_respaldo, asignacion=asignacion, nariz=nariz)[0], t)


def con_cara_y_movimiento(x):
    """N15: (..., T, D + 3) con la nariz al final (secuencia(..., nariz=True)) → más 4 números por
    mano: su muñeca respecto a la nariz (2; ceros si la nariz no es creíble) y su velocidad, el
    cambio de la muñeca desde el cuadro anterior (2). Todo por la presencia: una mano que no se ve
    da ceros, y la velocidad solo cuenta si la mano se ve en los dos cuadros. Da a la red el lugar
    respecto a la cara y el movimiento ya calculados, que con la entrada de siempre tendría que
    deducir."""
    if x.shape[-1] < D + CANALES_NARIZ:
        raise ValueError("con_cara_y_movimiento necesita la nariz: secuencia(..., nariz=True)")
    nariz, creible = x[..., D:D + 2], x[..., D + 2:D + 3]
    partes = []
    for b in (0, POR_MANO):
        presencia = x[..., b + 62:b + 63]
        muneca = x[..., b:b + 2]
        velocidad = np.zeros_like(muneca)
        velocidad[..., 1:, :] = (muneca[..., 1:, :] - muneca[..., :-1, :]) * presencia[..., 1:, :] * presencia[..., :-1, :]
        partes += [(muneca - nariz) * presencia * creible, velocidad]
    return np.concatenate([x, *partes], axis=-1)


def geometria_de_mano(forma, presencia):
    """forma: (..., 60) puntos 1–20 con la muñeca en el origen; presencia: (...,).
    Devuelve (..., 30): 15 ángulos de flexión (radianes, uno por articulación
    de cada dedo), 10 distancias entre puntas y 5 de cada punta a la muñeca,
    todo multiplicado por la presencia (una mano ausente queda en ceros)."""
    P = forma.reshape(*forma.shape[:-1], 20, 3)
    P = np.concatenate([np.zeros_like(P[..., :1, :]), P], axis=-2)
    angulos = []
    for dedo in DEDOS:
        for k in range(1, 4):
            u = P[..., dedo[k - 1], :] - P[..., dedo[k], :]
            v = P[..., dedo[k + 1], :] - P[..., dedo[k], :]
            coseno = (u * v).sum(-1) / (np.linalg.norm(u, axis=-1) * np.linalg.norm(v, axis=-1) + 1e-6)
            angulos.append(np.arccos(np.clip(coseno, -1, 1)))
    entre_puntas = [np.linalg.norm(P[..., i, :] - P[..., j, :], axis=-1)
                    for a, i in enumerate(PUNTAS) for j in PUNTAS[a + 1:]]
    a_muneca = [np.linalg.norm(P[..., i, :], axis=-1) for i in PUNTAS]
    return np.stack(angulos + entre_puntas + a_muneca, axis=-1) * presencia[..., None]


def con_geometria(x):
    """(..., D) → (..., D_CON_GEOMETRIA): la entrada más la geometría de las dos manos."""
    partes = [geometria_de_mano(x[..., b + 2:b + 62], x[..., b + 62]) for b in (0, POR_MANO)]
    return np.concatenate([x, *partes], axis=-1)
