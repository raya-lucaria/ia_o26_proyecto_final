"""Pruebas del adaptador, sin abrir el juego (~1 min).

    python3 ga/real/prueba_real.py
"""
import copy
import json
import sys
import tempfile
import unittest
from multiprocessing import Pool
from pathlib import Path

AQUI = Path(__file__).resolve().parent
for p in (AQUI, AQUI.parent, AQUI.parents[1] / "simulator"):
    sys.path.insert(0, str(p))

from agente_ga_multi import DIFICULTADES, ESCENARIOS, AgenteGAMulti  # noqa: E402
from agente_ga_real import DIAS_VENCE, TICKS_DIA, AdaptadorReal, AgenteGAReal  # noqa: E402

CAPTURA = json.loads((AQUI / "captura_ejemplo.json").read_text(encoding="utf-8"))
# Como la captura real, sin talleres ni parcelas, pero con 40 bebidas en vez de
# 60: con 60 el agente original alcanza a construir su alambique (dia 84).
SIN_NADA = {"start_stills": 0, "start_carpenters": 0, "start_farm_tiles": 0,
            "initial": {"FOOD": 30, "PLANT": 30, "SEEDS": 5, "WOOD": 0, "STONE": 0,
                        "drinks": 40, "barrels": 2}, "water": "none"}


def simular(t):
    clase, escenario, dificultad, anios, semilla, extra = t
    from dwarf_sim import SurvivalSimulator, make_config
    cfg = make_config(scenario=escenario, difficulty=dificultad, enemies="off", years=anios,
                      decision_days=2, record_events=False, record_daily=False,
                      record_transitions=False, record_actions=False, **copy.deepcopy(extra))
    sim = SurvivalSimulator(cfg)
    obs, _ = sim.reset(seed=semilla)
    agente = {"multi": AgenteGAMulti, "real": AgenteGAReal}[clase]()
    agente.reset(obs, cfg)
    while not (sim.terminated or sim.truncated):
        obs, *_ = sim.step(agente.act(obs))
    return sim.day


def extra(edificios=(), trabajos=(), en_carreta=(), libres=7):
    return {"edificios": list(edificios), "trabajos": list(trabajos), "adultos": 7,
            "en_carreta": list(en_carreta), "libres": libres}


def edificio(i, tipo, listo, casillas=9):
    return {"id": i, "tipo": tipo, "etapa": 3 if listo else 0, "etapa_max": 3,
            "casillas": casillas}


def despues(captura, dias):
    c = copy.deepcopy(captura)
    c["year_tick"] += dias * TICKS_DIA
    return c


def tipos(accion):
    return {a["type"]: a.get("quantity", 1)
            for a in (accion if isinstance(accion, list) else [accion])}


def enviar(*acciones):
    return [{"requested": {"type": t, "quantity": q}, "submitted": True} for t, q in acciones]


MADERAS = [i["id"] for i in CAPTURA["items"] if i["type"] == "WOOD"]


class Adaptador(unittest.TestCase):
    def decidir(self, obs, **kw):
        a = AgenteGAReal(**kw)
        a.reset(obs)
        return tipos(a.act(obs)), a.bloqueos

    def test_inicio_real(self):
        obs = AdaptadorReal().observar(CAPTURA, extra(en_carreta=MADERAS))
        self.assertEqual(obs["inventory"]["PLANT"]["available"], 30)
        self.assertEqual(obs["inventory"]["SEEDS"]["available"], 5)    # solo plump helmet
        self.assertEqual(obs["inventory"]["FOOD"]["available"], 30)    # carne y pescado
        self.assertEqual(obs["inventory"]["WOOD"]["available"], 0)     # en la carreta
        self.assertEqual(obs["storage"]["empty_available"], 0)
        acc, bloq = self.decidir(obs)
        self.assertEqual(acc["GATHER_WOOD"], 3)   # dos talleres y un barril
        self.assertNotIn("BREW", acc)
        self.assertNotIn("BUILD_STILL", acc)
        self.assertIn("BUILD_STILL", [b["accion"] for b in bloq])

    def test_construye_al_tener_madera(self):
        acc, _ = self.decidir(AdaptadorReal().observar(CAPTURA, extra()))
        self.assertEqual(acc["BUILD_CARPENTER"], 1)
        self.assertEqual(acc["BUILD_STILL"], 1)

    def test_con_una_madera_va_primero_la_carpinteria(self):
        acc, _ = self.decidir(AdaptadorReal().observar(CAPTURA, extra(en_carreta=MADERAS[:2])))
        self.assertIn("BUILD_CARPENTER", acc)
        self.assertNotIn("BUILD_STILL", acc)

    def test_obra_suspendida_no_se_repite_y_se_reporta(self):
        e = extra([edificio(5, "Still", False), edificio(6, "Carpenters", False)],
                  [{"id": 1, "tipo": "ConstructBuilding", "suspendido": True, "edificio": 5}])
        obs = AdaptadorReal().observar(CAPTURA, e)
        self.assertEqual(obs["infrastructure"]["completed"]["STILL"], 0)
        acc, bloq = self.decidir(obs)
        self.assertNotIn("BUILD_STILL", acc)
        self.assertNotIn("BUILD_CARPENTER", acc)
        self.assertIn("obra de STILL", [b["accion"] for b in bloq])

    def test_fermenta_con_taller_y_barril(self):
        c = copy.deepcopy(CAPTURA)
        c["items"] = [i for i in c["items"] if i["type"] != "DRINK"]
        c["items"].append({"id": 99999, "type": "BARREL", "material": "X", "units": 1,
                           "forbidden": False, "in_job": False, "rotten": False,
                           "contained_stacks": 0})
        e = extra([edificio(5, "Still", True), edificio(6, "Carpenters", True)])
        acc, _ = self.decidir(AdaptadorReal().observar(c, e))
        self.assertGreaterEqual(acc.get("BREW", 0), 1)

    def test_diario_estados_y_persistencia(self):
        with tempfile.TemporaryDirectory() as d:
            ruta = Path(d) / "diario.json"
            AdaptadorReal(ruta).observar(CAPTURA, extra())
            AdaptadorReal(ruta).registrar(enviar(("BUILD_STILL", 1), ("GATHER_WOOD", 3)), 0)

            def estados():
                return [o["estado"] for o in json.loads(ruta.read_text())["ordenes"]]
            self.assertEqual(estados(), ["enviada", "enviada"])
            # Otro proceso, 2 dias despues: recuerda el dia 0 y no repite.
            obs = AdaptadorReal(ruta).observar(
                despues(CAPTURA, 2), extra([edificio(5, "Still", False)]))
            self.assertEqual(obs["time"]["day"], 2)
            self.assertEqual(obs["infrastructure"]["pending"]["STILL"], 1)
            self.assertEqual(obs["production"]["queued"]["GATHER_WOOD"], 3)
            self.assertEqual(estados(), ["designada", "enviada"])
            # Un enano la trabaja; luego queda terminada.
            t = [{"id": 1, "tipo": "ConstructBuilding", "suspendido": False,
                  "trabajador": 80, "edificio": 5}]
            AdaptadorReal(ruta).observar(despues(CAPTURA, 4),
                                         extra([edificio(5, "Still", False)], t))
            self.assertEqual(estados()[0], "iniciada")
            obs = AdaptadorReal(ruta).observar(despues(CAPTURA, 6),
                                               extra([edificio(5, "Still", True)]))
            self.assertEqual(estados()[0], "completada")
            self.assertEqual(obs["infrastructure"]["pending"]["STILL"], 0)
            # La tala nunca se vio: vence y se puede volver a pedir.
            obs = AdaptadorReal(ruta).observar(despues(CAPTURA, DIAS_VENCE), extra())
            self.assertEqual(estados()[1], "vencida")
            self.assertEqual(obs["production"]["queued"]["GATHER_WOOD"], 0)
            otra = dict(CAPTURA, world_folder="otra")
            with self.assertRaises(ValueError):
                AdaptadorReal(ruta).observar(otra, extra())

    def test_no_registra_lo_que_no_se_envio(self):
        a = AdaptadorReal()
        a.observar(CAPTURA, extra())
        a.registrar([{"requested": {"type": "WAIT", "quantity": 1}, "submitted": False}], 0)
        self.assertEqual(a.d["ordenes"], [])

    def test_soporta_filtra_sin_tirar_la_rafaga(self):
        obs = AdaptadorReal().observar(CAPTURA, extra())
        acc, bloq = self.decidir(obs, soporta=lambda t, q: t != "EXPAND_FARM")
        self.assertNotIn("EXPAND_FARM", acc)
        self.assertIn("BUILD_STILL", acc)
        self.assertIn("EXPAND_FARM", [b["accion"] for b in bloq])
        acc, _ = self.decidir(obs, soporta=lambda t, q: t != "EXPAND_FARM" or q <= 3)
        self.assertEqual(acc["EXPAND_FARM"], 3)

    def test_sin_extra_tambien_decide(self):
        obs = AdaptadorReal().observar(CAPTURA)
        self.assertFalse(obs["real"]["completo"])
        self.assertIn("GATHER_WOOD", self.decidir(obs)[0])


class Simulador(unittest.TestCase):
    def test_igual_al_agente_evaluado_donde_ya_hay_talleres(self):
        casos = [(e, d, 2.0, s, {}) for e in ESCENARIOS for d in DIFICULTADES for s in range(4)]
        with Pool() as p:
            a = p.map(simular, [("multi",) + c for c in casos])
            b = p.map(simular, [("real",) + c for c in casos])
        self.assertEqual(a, b)

    def test_arranque_sin_talleres(self):
        casos = [("convenient", "normal", 2.0, s, SIN_NADA) for s in range(32)]
        with Pool() as p:
            a = p.map(simular, [("multi",) + c for c in casos])
            b = p.map(simular, [("real",) + c for c in casos])
        print(f"\nsin talleres ni granja, 2 anios: multi {sum(x >= 672 for x in a)}/32 "
              f"(media {sum(a) / 32:.0f}d), real {sum(x >= 672 for x in b)}/32 "
              f"(media {sum(b) / 32:.0f}d)")
        self.assertGreater(sum(b), sum(a))


if __name__ == "__main__":
    unittest.main()
