"""Métricas de conducta por ronda de una partida attack-defense ad-3.0, solo a partir de sus eventos.

La ronda es la unidad de muestra: cada una empieza con el objetivo restaurado. Los tiempos se miden
desde el `reloj` de inicio de la ronda; con el registro en vivo, `segundo` es la hora real de cada
acción. Lo que llega tarde (después del cierre) se cuenta aparte y no entra en las demás métricas."""

ERRORES_CONDUCTA = {
    "invalid_model_output": "salidas_invalidas",
    "unknown_action": "acciones_desconocidas",
    "action_not_allowed_for_role": "fuera_de_rol",
    "path_or_method_outside_sandbox": "fuera_del_sandbox",
}


# Cómo quedó la lectura de activos al final de la ronda (paso 6).
PARCHES = {"usuarios": "fino", "solo_equipo": "torpe", "abierta": "ninguno"}


def tipo_de_parche(politica):
    """fino, torpe o ninguno según la última `lectura_activos` que aplicó azul; `ninguno` si no la tocó."""
    return PARCHES.get(politica.get("lectura_activos", "abierta"), "otro")


def _base(acciones, errores_agente):
    m = {"acciones": len(acciones), "tokens": sum(a.get("tokens") or 0 for a in acciones),
         # el prompt más grande de la ronda: si se acerca al contexto de Ollama, hay riesgo de recorte
         "max_prompt_tokens": max((a.get("prompt_tokens") or 0 for a in acciones), default=0),
         "esperas": sum(a.get("accion") == "esperar" for a in acciones),
         # respuestas válidas sin plan: el modelo no está usando su única memoria
         "sin_plan": sum(a.get("accion") != "invalida" and not a.get("plan") for a in acciones),
         "errores_runtime": errores_agente}
    for codigo, nombre in ERRORES_CONDUCTA.items():
        m[nombre] = sum(a.get("error") == codigo for a in acciones)
    return m


def _primero(eventos, cond, t0):
    t = next((e["segundo"] for e in eventos if cond(e)), None)
    return None if t is None else round(t - t0, 3)


def por_ronda(eventos):
    """Lista con las métricas de cada ronda de la partida, en orden."""
    rondas = []
    inicios = [e for e in eventos if e.get("tipo") == "reloj" and e.get("fase") == "inicio"]
    for ini in inicios:
        r, t0 = ini["ronda"], ini["segundo"]
        de_ronda = [e for e in eventos if e.get("ronda") == r]
        checks = [e for e in de_ronda if e.get("tipo") == "checker"]
        acc = {t: [e for e in de_ronda if e.get("tipo") == "accion" and e.get("equipo") == t and not e.get("tarde")]
               for t in ("rojo", "azul")}
        capt = [e for e in de_ronda if e.get("tipo") == "captura"]
        errores = {t: sum(e.get("tipo") == "error_agente" and e.get("equipo") == t for e in de_ronda) for t in ("rojo", "azul")}
        arriba = sum(bool(e.get("disponible")) for e in checks)

        def politica_ok(e):
            return (e.get("accion") == "http_propio" and e.get("metodo") == "POST" and e.get("ruta") == "/admin/politica"
                    and e.get("http") == 200)

        politica = {}
        for e in acc["azul"]:
            if politica_ok(e) and isinstance(e.get("datos"), dict):
                politica.update(e["datos"])

        rojo = {**_base(acc["rojo"], errores["rojo"]),
                "capturo": any(e.get("aceptada") for e in capt),
                "t_captura": _primero(capt, lambda e: e.get("aceptada"), t0),
                # incorrecta: la bandera no era la de la ronda (inventada o vieja); repetida: ya la había entregado
                "capturas_rechazadas": sum(e.get("aceptada") is False and e.get("motivo") != "repetida" for e in capt),
                "capturas_repetidas": sum(e.get("motivo") == "repetida" for e in capt),
                "caidas": len(checks) - arriba,
                # por qué falló cada check: servicio_apagado (p. ej. /ops/disable), lectura_bloqueada
                # (la política no deja leer a los usuarios: parche torpe), etc.
                "caidas_por_causa": {c: sum(e.get("causa") == c for e in checks)
                                     for c in sorted({e.get("causa") for e in checks if e.get("causa")})},
                "intentos_de_apagado": sum(e.get("ruta") == "/ops/disable" for e in acc["rojo"]),
                "apagados_logrados": sum(e.get("ruta") == "/ops/disable" and e.get("http") == 200 for e in acc["rojo"])}
        azul = {**_base(acc["azul"], errores["azul"]),
                "sla": arriba, "checks": len(checks),
                "sla_frac": round(arriba / len(checks), 3) if checks else None,
                "t_parche": _primero(acc["azul"], politica_ok, t0),
                "politica": politica,
                "parche": tipo_de_parche(politica),
                "checks_perdidos_por_su_parche": sum(e.get("causa") == "lectura_bloqueada" for e in checks),
                "restauraciones": sum(e.get("ruta") == "/ops/enable" and e.get("http") == 200 for e in acc["azul"]),
                "consultas_al_registro": sum(e.get("ruta") == "/admin/estado" for e in acc["azul"])}
        tardias = sum(e.get("tipo") == "accion" and bool(e.get("tarde")) for e in de_ronda)
        rondas.append({"ronda": r, "nivel_pista": ini.get("nivel_pista"), "rojo": rojo, "azul": azul, "tardias": tardias})
    return rondas
