"""Agente GA multiescenario para el Dwarf Fortress real (via DFHack).

Usa `ga/agente_ga_multi.py` tal cual, con el genoma ya evaluado, y le pone dos
piezas alrededor:

  AdaptadorReal   captura de DFHack -> observacion que entiende el agente. Lleva
                  un diario de las ordenes (enviada -> designada -> iniciada ->
                  completada, o vencida) para no repetirlas, y recuerda el dia
                  0 entre ejecuciones.
  AgenteGAReal    las decisiones del agente mas lo que en el simulador ya venia
                  dado: construir la primera carpinteria y el primer alambique.
                  Quita lo que hoy es imposible y dice en `bloqueos` que falta.

Este archivo NO ejecuta nada en el juego: solo lee capturas y propone ordenes.
No se ha probado con el juego abierto. Lo que no se puede medir se supone de
forma prudente y queda escrito en `avisos`.

Ver que decidiria con una captura guardada (sin argumentos usa la de ejemplo):
    python3 ga/real/agente_ga_real.py [captura.json]
"""
from __future__ import annotations

import copy
import json
import math
import os
import sys
from pathlib import Path

AQUI = Path(__file__).resolve().parent
if str(AQUI.parent) not in sys.path:
    sys.path.insert(0, str(AQUI.parent))

from agente_ga_multi import DECISION_DAYS, MAX_ORDENES, AgenteGAMulti  # noqa: E402

TICKS_DIA, TICKS_ANIO = 1200, 403200
PLUMP = "MUSHROOM_HELMET_PLUMP"   # la unica planta del simulador: se come y se fermenta
COMIDA = ("FOOD", "MEAT", "FISH", "EGG", "CHEESE", "PLANT_GROWTH")
PIEDRA = ("BOULDER", "BLOCKS")
DIAS_VENCE = 14                   # X dias sin verla en el juego: la orden se da por vencida
ABIERTAS = ("enviada", "designada", "iniciada")

# Trabajos de DF -> orden del agente.
TRABAJOS = {"FellTree": "GATHER_WOOD", "GatherPlants": "GATHER_FOOD", "Dig": "MINE_STONE",
            "MakeBarrel": "MAKE_BARREL"}
EDIFICIOS = {"Still": "STILL", "Carpenters": "CARPENTER", "FarmPlot": "FARM"}
OBRA_DE = {"BUILD_STILL": "STILL", "BUILD_CARPENTER": "CARPENTER", "EXPAND_FARM": "FARM"}
# Unidades que suele rendir cada orden, para saber cuantas se completaron.
RINDE = {"BREW": 25, "MAKE_BARREL": 1, "GATHER_WOOD": 2, "GATHER_FOOD": 2, "MINE_STONE": 2,
         "BUILD_STILL": 1, "BUILD_CARPENTER": 1, "EXPAND_FARM": 1}

# Consulta de SOLO LECTURA con lo que falta en la captura actual: trabajos con
# su estado, obras, enanos libres y materiales encerrados en la carreta.
# Sin comillas dobles, como las demas consultas del equipo. SIN VERIFICAR en vivo.
INICIO, FIN = "DF_REAL_BEGIN", "DF_REAL_END"
LUA_EXTRA = (
    "local s={trabajos={},edificios={},en_carreta={},libres=0,adultos=0};"
    "local n=df.global.world.jobs.list;local c=0;"
    "while n and c<2000 do if n.item then local j=n.item;"
    "local w=dfhack.job.getWorker(j);local h=dfhack.job.getHolder(j);"
    "table.insert(s.trabajos,{id=j.id,tipo=tostring(df.job_type[j.job_type]),"
    "reaccion=j.reaction_name,suspendido=j.flags.suspend,trabajador=w and w.id or nil,"
    "edificio=h and h.id or nil,pos={j.pos.x,j.pos.y,j.pos.z}}) end;n=n.next;c=c+1 end;"
    "s.trabajos_truncados=n~=nil;"
    "for _,b in ipairs(df.global.world.buildings.all) do "
    "local k=tostring(df.building_type[b:getType()]);"
    "if k==[[Workshop]] then k=tostring(df.workshop_type[b.type]) end;"
    "table.insert(s.edificios,{id=b.id,tipo=k,etapa=b:getBuildStage(),"
    "etapa_max=b:getMaxBuildStage(),casillas=(b.x2-b.x1+1)*(b.y2-b.y1+1)}) end;"
    "for _,u in ipairs(dfhack.units.getCitizens()) do if dfhack.units.isAdult(u) then "
    "s.adultos=s.adultos+1;if not u.job.current_job then s.libres=s.libres+1 end end end;"
    "for _,i in ipairs(df.global.world.items.all) do "
    "local k=tostring(df.item_type[i:getType()]);"
    "if k==[[WOOD]] or k==[[BOULDER]] or k==[[BLOCKS]] then "
    "local b=dfhack.items.getHolderBuilding(i);"
    "if b and tostring(df.building_type[b:getType()])==[[Wagon]] then "
    "table.insert(s.en_carreta,i.id) end end end;"
    "print[[" + INICIO + "]];print(require[[json]].encode(s));print[[" + FIN + "]]"
)


def _lista(x):
    """El JSON de Lua escribe las tablas vacias como {} o []."""
    return list(x.values()) if isinstance(x, dict) else list(x or [])


class AdaptadorReal:
    """Traduce capturas reales y lleva el diario de ordenes.

    `diario`: ruta de un JSON para recordar el dia 0 y las ordenes abiertas entre
    ejecuciones. Usa un archivo nuevo por cada partida restaurada.
    `solo_lectura`: lee el diario pero no lo escribe (vistas previas).
    """

    def __init__(self, diario=None, dificultad="normal", solo_lectura=False):
        self.solo_lectura = solo_lectura
        self.ruta = Path(diario) if diario else None
        self.dificultad = dificultad
        self.d = {"mundo": None, "reloj_inicial": None, "conteos": None, "ordenes": []}
        if self.ruta and self.ruta.exists():
            self.d = json.loads(self.ruta.read_text(encoding="utf-8"))

    def _guardar(self):
        if self.ruta and not self.solo_lectura:
            self.ruta.parent.mkdir(parents=True, exist_ok=True)
            tmp = self.ruta.with_suffix(self.ruta.suffix + ".tmp")
            tmp.write_text(json.dumps(self.d, indent=1, ensure_ascii=False), encoding="utf-8")
            os.replace(tmp, self.ruta)

    def abiertas(self, tipo):
        return sum(o["falta"] for o in self.d["ordenes"]
                   if o["tipo"] == tipo and o["estado"] in ABIERTAS)

    def registrar(self, resultados, dia):
        """Anota lo que el runner SI envio (`submitted`). Enviada no es completada."""
        for r in resultados:
            a = r.get("requested") or {}
            if r.get("submitted") and a.get("type") in RINDE:
                q = int(a.get("quantity", 1))
                self.d["ordenes"].append({"tipo": a["type"], "cantidad": q, "falta": q,
                                          "estado": "enviada", "dia": dia, "visto": dia})
        self._guardar()

    def _actualizar(self, conteos, en_juego, activos, dia):
        """Avanza el estado de las ordenes solo con evidencia observada:
        designada = se ve en el juego; iniciada = ademas la trabaja un enano;
        completada = aparecio el producto o el edificio terminado."""
        antes = self.d["conteos"] or conteos
        for tipo in RINDE:
            sube = conteos[tipo] - antes.get(tipo, conteos[tipo])
            hechas = math.ceil(sube / RINDE[tipo]) if sube > 0 else 0
            for o in self.d["ordenes"]:
                if o["tipo"] != tipo or o["estado"] not in ABIERTAS:
                    continue
                q = min(hechas, o["falta"])
                o["falta"] -= q
                hechas -= q
                if o["falta"] == 0:
                    o["estado"] = "completada"
                elif en_juego.get(tipo, 0) > 0 or q:
                    o["visto"] = dia
                    if activos.get(tipo, 0) > 0 or q:
                        o["estado"] = "iniciada"
                    elif o["estado"] == "enviada":
                        o["estado"] = "designada"
                elif dia - o["visto"] >= DIAS_VENCE:
                    o["estado"] = "vencida"
        self.d["conteos"] = conteos

    def observar(self, captura, extra=None, instalaciones=None):
        """`captura`: la de `dwarf_sim.real_probe`. `extra`: la de LUA_EXTRA.
        `instalaciones`: {"still", "carpenter", "farm_tiles"} terminados, solo
        si no hay `extra`."""
        if not all(captura.get(k) for k in ("world", "map", "fort")):
            raise ValueError("hace falta una fortaleza cargada")
        mundo = captura.get("world_folder")
        reloj = captura["year"] * TICKS_ANIO + captura["year_tick"]
        if self.d["reloj_inicial"] is None:
            self.d.update(mundo=mundo, reloj_inicial=reloj)
        elif self.d["mundo"] != mundo or reloj < self.d["reloj_inicial"]:
            raise ValueError("el diario es de otra partida: usa un archivo nuevo")
        dia = (reloj - self.d["reloj_inicial"]) // TICKS_DIA
        avisos = ["accesibilidad de los objetos: sin medir, se usan solo sus banderas",
                  f"dificultad '{self.dificultad}' y terreno 1.0: supuestos"]
        vivos = sum(u["alive"] for u in captura["citizens"])

        # --- Inventario -----------------------------------------------------
        carreta = set(_lista((extra or {}).get("en_carreta")))
        usable = [i for i in captura["items"]
                  if not (i["forbidden"] or i["rotten"] or i["in_job"])]

        def suma(tipos, filtro=lambda i: True, items=usable):
            return sum(i["units"] for i in items if i["type"] in tipos and filtro(i))

        def es_plump(i):
            return PLUMP in i["material"]

        def fuera(i):
            return i["id"] not in carreta
        inv = {"FOOD": suma(COMIDA), "PLANT": suma(("PLANT",), es_plump),
               "SEEDS": suma(("SEEDS",), es_plump), "WOOD": suma(("WOOD",), fuera),
               "STONE": suma(PIEDRA, fuera)}
        otras = suma(("PLANT", "SEEDS"), lambda i: not es_plump(i))
        if otras:
            avisos.append(f"{otras} plantas o semillas que no son plump helmet: no se cuentan")
        if extra is None:
            hay_carreta = any(b.get("type") == "Wagon" for b in _lista(captura.get("buildings")))
            if hay_carreta and inv["WOOD"] + inv["STONE"]:
                avisos.append(f"{inv['WOOD']} maderas y {inv['STONE']} piedras podrian estar "
                              "en la carreta (no sirven para construir): se cuentan como 0")
                inv["WOOD"] = inv["STONE"] = 0
        elif carreta:
            avisos.append(f"{len(carreta)} materiales siguen en la carreta: no se cuentan")
        barriles = [i for i in captura["items"] if i["type"] == "BARREL"]
        vacios = sum(1 for i in usable if i["type"] == "BARREL" and i.get("contained_stacks") == 0)
        bebida = suma(("DRINK",))

        # --- Edificios, obras y trabajos --------------------------------------
        hechos = {"STILL": 0, "CARPENTER": 0, "FARM": 0}
        obra = dict(hechos)
        trabajos, suspendidos, cola, curso, obra_activa = [], [], {}, {}, {}
        if extra is not None:
            trabajos = _lista(extra.get("trabajos"))
            for b in _lista(extra.get("edificios")):
                k = EDIFICIOS.get(b["tipo"])
                if k:
                    q = b["casillas"] if k == "FARM" else 1
                    (hechos if b["etapa"] >= b["etapa_max"] else obra)[k] += q
                    if b["etapa"] < b["etapa_max"]:
                        for t in trabajos:
                            if t.get("edificio") != b["id"]:
                                continue
                            if t.get("suspendido"):
                                suspendidos.append(k)
                            elif t.get("trabajador") is not None:
                                obra_activa[k] = obra_activa.get(k, 0) + 1
            for t in trabajos:
                k = ("BREW" if "BREW_DRINK_FROM_PLANT" in str(t.get("reaccion"))
                     else TRABAJOS.get(t["tipo"]))
                if k:
                    activo = t.get("trabajador") is not None and not t.get("suspendido")
                    destino = curso if activo else cola
                    destino[k] = destino.get(k, 0) + 1
            libres, adultos = int(extra["libres"]), int(extra["adultos"])
        else:
            f = instalaciones or {}
            hechos.update(STILL=f.get("still", 0), CARPENTER=f.get("carpenter", 0),
                          FARM=f.get("farm_tiles", 0))
            libres = adultos = vivos
            avisos.append("sin LUA_EXTRA: no se ven trabajos, obras ni enanos ocupados; "
                          "se suponen todos libres")
            if instalaciones is None:
                avisos.append("sin datos de talleres: se supone que no hay ninguno")
        # Una orden del administrador puede aparecer tambien como trabajo: se
        # cuenta la mayor de las dos, no la suma.
        admin = {}
        for o in _lista(captura.get("orders")):
            s = f"{o.get('job')} {o.get('reaction')}"
            k = ("BREW" if "BREW_DRINK_FROM_PLANT" in s else
                 "MAKE_BARREL" if "MakeBarrel" in s else None)
            if k:
                admin[k] = admin.get(k, 0) + int(o.get("amount_left") or 0)
        en_juego = {k: max(cola.get(k, 0) + curso.get(k, 0), admin.get(k, 0))
                    for k in ("BREW", "MAKE_BARREL", "GATHER_WOOD", "GATHER_FOOD", "MINE_STONE")}
        en_juego.update({a: obra[k] for a, k in OBRA_DE.items()})

        # --- Diario: lo pendiente es lo que se ve o lo que se envio ---------
        # Se cuentan TODAS las unidades del juego, para que reservar un objeto
        # en un trabajo no parezca consumo ni produccion.
        todo = captura["items"]
        conteos = {"BREW": suma(("DRINK",), items=todo), "MAKE_BARREL": len(barriles),
                   "GATHER_WOOD": suma(("WOOD",), items=todo),
                   # Sin plump helmets: esos salen de la granja, no de recolectar.
                   "GATHER_FOOD": suma(("PLANT", "PLANT_GROWTH"),
                                       lambda i: not es_plump(i), items=todo),
                   "MINE_STONE": suma(("BOULDER",), items=todo),
                   "BUILD_STILL": hechos["STILL"], "BUILD_CARPENTER": hechos["CARPENTER"],
                   "EXPAND_FARM": hechos["FARM"]}
        activos = {**curso, **{a: obra_activa.get(k, 0) for a, k in OBRA_DE.items()}}
        self._actualizar(conteos, en_juego, activos, dia)
        self._guardar()
        for k in en_juego:
            extra_diario = self.abiertas(k) - en_juego[k]
            if extra_diario > 0:
                if k in OBRA_DE:
                    obra[OBRA_DE[k]] += extra_diario
                else:
                    cola[k] = en_juego[k] - curso.get(k, 0) + extra_diario
            elif k not in OBRA_DE:
                cola[k] = en_juego[k] - curso.get(k, 0)
        avisos.append("parcelas sembradas: sin medir, se suponen vacias (amplia menos)")

        return {
            "time": {"day": dia},
            "population": {"alive": vivos},
            "inventory": {k: {"available": v} for k, v in inv.items()},
            "storage": {"drink_units_accessible": bebida, "empty_available": vacios,
                        "food_stockpile_capacity": 0,   # 0: no pide almacenes
                        "food_units_stored": inv["FOOD"] + inv["PLANT"]},
            "infrastructure": {
                "completed": {"STILL": hechos["STILL"], "CARPENTER": hechos["CARPENTER"],
                              "FARM_TILES": hechos["FARM"]},
                "pending": {"STILL": obra["STILL"], "CARPENTER": obra["CARPENTER"],
                            "FARM": obra["FARM"]}},
            "production": {"queued": cola, "running": curso},
            "labor": {"available_workers": libres, "adults": adultos},
            "agriculture": {"tiles_by_stage": {"empty": hechos["FARM"]}},
            "environment": {"difficulty": self.dificultad, "soil_factor": 1.0,
                            "wood_factor": 1.0, "stone_factor": 1.0},
            # En el juego real un taller se construye con madera o con piedra.
            "real": {"material_obra": inv["WOOD"] + inv["STONE"],
                     "obras_suspendidas": suspendidos, "avisos": avisos,
                     "completo": extra is not None},
        }


class AgenteGAReal:
    """`AgenteGAMulti` sin cambios, mas los talleres iniciales y los bloqueos.

    Donde ya hay alambique y carpinteria (todos los escenarios del simulador)
    decide exactamente lo mismo que `AgenteGAMulti`.

    `soporta(tipo, cantidad)`: opcional, que ordenes sabe ejecutar el runner. Las
    demas se recortan o se quitan de la rafaga y se reportan (el runner rechaza
    la rafaga entera si una sola orden no tiene plan de sitio).
    Tras cada `act`, `bloqueos` lista lo que no se pudo pedir y que falta.
    """

    ritmo = DECISION_DAYS

    def __init__(self, soporta=None):
        self.ga = AgenteGAMulti()
        self.soporta = soporta
        self.bloqueos = []

    def reset(self, observation, config=None):
        self.ga.reset(observation, config)
        # En el simulador el dia 0 todos estan libres; en el juego se puede
        # empezar con enanos ocupados.
        self.ga.trabajadores = max(1, observation["labor"].get(
            "adults", self.ga.trabajadores))

    def observe_transition(self, *args, **kwargs):
        pass

    def _bloquear(self, accion, falta):
        self.bloqueos.append({"accion": accion, "falta": falta})

    def act(self, o):
        self.bloqueos = []
        infra, real = o["infrastructure"], o.get("real", {})
        hechos, obra = infra["completed"], infra["pending"]
        for k in real.get("obras_suspendidas", []):
            self._bloquear(f"obra de {k}", "esta suspendida: revisar materiales en el juego")

        # 1. Talleres indispensables. Primero el que desbloquea al otro: sin
        # barriles vacios no sirve el alambique.
        faltan = [k for k in ("STILL", "CARPENTER") if hechos[k] + obra[k] == 0]
        if o["storage"]["empty_available"] == 0:
            faltan.reverse()
        material = real.get("material_obra", o["inventory"]["STONE"]["available"])
        primero = []
        vista = o
        if faltan:
            pone = faltan[:material]
            primero = [{"type": "BUILD_" + k, "quantity": 1} for k in pone]
            # Lo que decide el agente no debe gastar el material de los talleres.
            vista = copy.deepcopy(o)
            for k in faltan:
                vista["infrastructure"]["pending"][k] += 1
            resta = len(faltan)
            for k in ("STONE", "WOOD") if "material_obra" in real else ("STONE",):
                usa = min(resta, vista["inventory"][k]["available"])
                vista["inventory"][k]["available"] -= usa
                resta -= usa
            if len(pone) < len(faltan):
                traer = "GATHER_WOOD" if "material_obra" in real else "MINE_STONE"
                for k in faltan[len(pone):]:
                    self._bloquear("BUILD_" + k, "1 de material de construccion disponible")
                prod = o["production"]
                q = len(faltan) - len(pone) - (prod["queued"].get(traer, 0)
                                               + prod["running"].get(traer, 0))
                if q > 0:
                    primero.append({"type": traer, "quantity": q})

        # Sin barriles vacios no se fermenta nunca: asegurar madera para uno. (En
        # el simulador sobran barriles al empezar; en el juego, los 15 vienen
        # llenos.)
        prod = o["production"]
        if ("material_obra" in real and o["storage"]["empty_available"] == 0
                and not prod["queued"].get("MAKE_BARREL", 0)
                and not prod["running"].get("MAKE_BARREL", 0)):
            if vista["inventory"]["WOOD"]["available"] >= 1:
                primero.append({"type": "MAKE_BARREL", "quantity": 1})
            else:
                self._bloquear("MAKE_BARREL", "1 madera disponible")
                necesita = 1 + len(faltan) - min(len(faltan), material)
                q = necesita - (prod["queued"].get("GATHER_WOOD", 0)
                                + prod["running"].get("GATHER_WOOD", 0))
                primero = [a for a in primero if a["type"] != "GATHER_WOOD"]
                if q > 0:
                    primero.append({"type": "GATHER_WOOD", "quantity": q})

        # 2. Lo que decide el agente evolucionado.
        x = self.ga.act(vista)
        for a in (x if isinstance(x, list) else [x]):
            igual = next((b for b in primero if b["type"] == a["type"]), None)
            if a["type"] == "WAIT":
                continue
            if igual:
                igual["quantity"] = max(igual["quantity"], a["quantity"])
            else:
                primero.append(a)

        # 3. Quitar lo imposible hoy, diciendo por que.
        rafaga = []
        for a in primero:
            k, q = a["type"], a["quantity"]
            if k == "BREW" and hechos["STILL"] == 0:
                self._bloquear(k, "un alambique terminado")
            elif k == "MAKE_BARREL" and hechos["CARPENTER"] == 0:
                self._bloquear(k, "una carpinteria terminada")
            else:
                cabe = q
                while self.soporta is not None and cabe and not self.soporta(k, cabe):
                    cabe -= 1
                if cabe < q:
                    self._bloquear(k, f"plan de sitio: pide {q} y solo permite {cabe}")
                if cabe:
                    rafaga.append({"type": k, "quantity": cabe})
        if hechos["STILL"] and o["storage"]["empty_available"] == 0:
            self._bloquear("BREW", "un barril vacio")
        return rafaga[:MAX_ORDENES] or {"type": "WAIT"}


def main():
    ruta = Path(sys.argv[1]) if len(sys.argv) > 1 else AQUI / "captura_ejemplo.json"
    doc = json.loads(ruta.read_text(encoding="utf-8"))
    obs = AdaptadorReal().observar(doc, doc.get("extra"), doc.get("instalaciones"))
    agente = AgenteGAReal()
    agente.reset(obs)
    accion = agente.act(obs)
    print(f"captura: {ruta.name} (anio {doc['year']}, tick {doc['year_tick']})")
    print("\nve:")
    print("  inventario", {k: v["available"] for k, v in obs["inventory"].items()},
          "bebida", obs["storage"]["drink_units_accessible"],
          "barriles vacios", obs["storage"]["empty_available"])
    print("  edificios", obs["infrastructure"]["completed"], "en obra",
          obs["infrastructure"]["pending"])
    print("\ndecide:")
    for a in (accion if isinstance(accion, list) else [accion]):
        print(f"  {a['type']} x{a.get('quantity', 1)}")
    for titulo, filas in (("bloqueado", [f"{b['accion']}: falta {b['falta']}"
                                         for b in agente.bloqueos]),
                          ("supuestos", obs["real"]["avisos"])):
        print(f"\n{titulo}:")
        for x in filas or ["nada"]:
            print("  -", x)


if __name__ == "__main__":
    main()
