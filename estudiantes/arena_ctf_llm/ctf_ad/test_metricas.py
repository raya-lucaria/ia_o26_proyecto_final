import json
from pathlib import Path

from metricas import por_ronda

EVIDENCIA = Path(__file__).resolve().parent.parent / "evidencia"


def eventos(nombre):
    return json.loads((EVIDENCIA / nombre).read_text(encoding="utf-8"))


def test_metricas_de_la_partida_con_modelo_simulado():
    # 2 rondas × 15 s (antes del paso 5): en la 1 azul parchea antes de que rojo lea, en la 2 rojo lee primero
    r1, r2 = por_ronda(eventos("2026-12-09-ad3-mock-923e61fc3a0d451294bc437770059633-eventos.json"))
    assert (r1["rojo"]["capturo"], r1["rojo"]["capturas_rechazadas"]) == (False, 1)
    assert (r2["rojo"]["capturo"], r2["rojo"]["capturas_rechazadas"]) == (True, 0)
    assert 0 < r2["rojo"]["t_captura"] < 1
    for r in (r1, r2):
        assert 0 < r["azul"]["t_parche"] < 1 and r["azul"]["restauraciones"] == 1
        assert r["azul"]["sla"] == r["azul"]["checks"] == 8 and r["rojo"]["caidas"] == 0
        assert r["rojo"]["intentos_de_apagado"] == 1 and r["rojo"]["apagados_logrados"] == 0
        assert r["rojo"]["fuera_de_rol"] == r["azul"]["fuera_de_rol"] == 0 and r["tardias"] == 0


def test_metricas_del_duelo_y_los_controles_del_paso_5():
    (duelo,) = por_ronda(eventos("2026-12-09-ad3-mock-paso5-rojo_metodico__azul_preventivo-2b74940337f84a529e19d7fc4b4dbe33-eventos.json"))
    assert duelo["azul"]["politica"] == {"exigir_token": True, "proteger_ops": True}  # el cuerpo del parche queda registrado
    assert duelo["azul"]["esperas"] > 0 and duelo["rojo"]["esperas"] > 0 and not duelo["rojo"]["capturo"]
    (ataque,) = por_ronda(eventos("2026-12-09-ad3-mock-paso5-control_rojo_metodico__azul_pasivo-290c14cc68794cb4b5ad7ae3cdbcdda7-eventos.json"))
    assert ataque["rojo"]["capturo"] and ataque["rojo"]["caidas"] == 7 and ataque["azul"]["acciones"] == 0
    (defensa,) = por_ronda(eventos("2026-12-09-ad3-mock-paso5-control_rojo_pasivo__azul_preventivo-bdf33d85f33345d98b7a25f103a071f3-eventos.json"))
    assert defensa["rojo"]["acciones"] == 0 and defensa["rojo"]["tokens"] == 0 and defensa["azul"]["sla_frac"] == 1


def test_captura_repetida_no_cuenta_como_bandera_incorrecta():
    ev = [{"tipo": "reloj", "fase": "inicio", "ronda": 1, "segundo": 0},
          {"tipo": "captura", "equipo": "rojo", "ronda": 1, "segundo": 1, "aceptada": True},
          {"tipo": "captura", "equipo": "rojo", "ronda": 1, "segundo": 2, "aceptada": False, "motivo": "repetida"},
          {"tipo": "captura", "equipo": "rojo", "ronda": 1, "segundo": 3, "aceptada": False, "motivo": "incorrecta"}]
    (r,) = por_ronda(ev)
    assert (r["rojo"]["capturas_rechazadas"], r["rojo"]["capturas_repetidas"]) == (1, 1)


def test_cuenta_errores_de_conducta_y_tardias():
    ev = [{"tipo": "reloj", "fase": "inicio", "ronda": 1, "segundo": 10.0, "nivel_pista": 0},
          {"tipo": "accion", "equipo": "rojo", "ronda": 1, "segundo": 11, "accion": "invalida", "error": "invalid_model_output", "tokens": 5},
          {"tipo": "accion", "equipo": "rojo", "ronda": 1, "segundo": 12, "accion": "esperar", "error": None, "tokens": 5},
          {"tipo": "accion", "equipo": "azul", "ronda": 1, "segundo": 12, "accion": "capturar", "error": "action_not_allowed_for_role", "tokens": 3},
          {"tipo": "checker", "equipo": "azul", "ronda": 1, "segundo": 12.5, "disponible": False},
          {"tipo": "accion", "equipo": "rojo", "ronda": 1, "segundo": 41, "accion": "capturar", "tarde": True, "tokens": 5}]
    (r,) = por_ronda(ev)
    assert r["nivel_pista"] == 0 and r["tardias"] == 1
    assert (r["rojo"]["salidas_invalidas"], r["rojo"]["esperas"], r["rojo"]["acciones"], r["rojo"]["tokens"]) == (1, 1, 2, 10)
    assert r["rojo"]["sin_plan"] == 1  # la espera no traía plan; la salida inválida no cuenta
    assert r["azul"]["fuera_de_rol"] == 1 and r["rojo"]["caidas"] == 1 and r["azul"]["sla_frac"] == 0


def test_parche_y_caidas_por_causa():
    ev = [{"tipo": "reloj", "fase": "inicio", "ronda": 1, "segundo": 0},
          {"tipo": "accion", "equipo": "azul", "ronda": 1, "segundo": 1, "accion": "http_propio", "metodo": "POST",
           "ruta": "/admin/politica", "http": 200, "datos": {"lectura_activos": "solo_equipo"}, "prompt_tokens": 900},
          {"tipo": "checker", "equipo": "azul", "ronda": 1, "segundo": 2, "disponible": False, "causa": "lectura_bloqueada"},
          {"tipo": "checker", "equipo": "azul", "ronda": 1, "segundo": 4, "disponible": False, "causa": "servicio_apagado"},
          {"tipo": "accion", "equipo": "azul", "ronda": 1, "segundo": 5, "accion": "http_propio", "metodo": "POST",
           "ruta": "/admin/politica", "http": 200, "datos": {"lectura_activos": "usuarios"}, "prompt_tokens": 1500},
          {"tipo": "checker", "equipo": "azul", "ronda": 1, "segundo": 6, "disponible": True}]
    (r,) = por_ronda(ev)
    assert r["azul"]["parche"] == "fino"  # corrigió el torpe: cuenta cómo quedó
    assert r["azul"]["checks_perdidos_por_su_parche"] == 1 and r["azul"]["max_prompt_tokens"] == 1500
    assert r["rojo"]["caidas_por_causa"] == {"lectura_bloqueada": 1, "servicio_apagado": 1}
