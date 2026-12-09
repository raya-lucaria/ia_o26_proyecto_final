"""Los datos reservados para la prueba final (B1).

La usan el entrenamiento del modelo publicado (exportar.entrenar_final) y la conversión de
sesiones propias (importar_propios), para que nada que entrene o decida algo toque la prueba
final antes de congelar el modelo. Los experimentos y la calibración P5 importan la misma regla
desde experimentos/comun.py.
"""

# Prueba final (B1; acuerdo del equipo del 2026-12-06): ni se entrena ni se mide con ellas hasta
# congelar el modelo. Del alias p4 son TODAS sus sesiones, no solo la del 3 de diciembre.
PERSONAS_RESERVADAS = ("uaemex-10", "uaemex-11", "propio-p4")
PREFIJO_SESIONES_RESERVADAS = "sesion_p4_"


def rechazar_reservadas(datos):
    """Falla si los datos traen a una persona o una sesión reservada para la prueba final."""
    personas = sorted(map(str, set(datos.persona) & set(PERSONAS_RESERVADAS)))
    sesiones = sorted({str(i).split("/")[0] for i in datos.ident if str(i).startswith(PREFIJO_SESIONES_RESERVADAS)})
    if personas or sesiones:
        raise ValueError(f"datos reservados para la prueba final: {personas + sesiones}")
