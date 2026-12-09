"""Partidas configuradas desde la GUI: catálogo por familia, validación y lectura de --config/--id.

La frontera del sandbox (hosts, rutas, métodos, redes) no es configurable: aquí solo se eligen
prompts, modelos, temperaturas, subconjuntos del catálogo real de herramientas o acciones con su
descripción, límites con tope y el escenario (casos, trazas, rondas)."""
import json
import re
from pathlib import Path

from jsonschema import Draft202012Validator, validators

from ctf_ad import runtime_agent
from orquestador import red, torneo
from orquestador.torneo import ESCENARIOS, RAIZ

FAMILIAS = ("mesa", "focos", "laboratorio", "ad")
ESQUEMA = json.loads((RAIZ / "contratos/lanzamiento.schema.json").read_text(encoding="utf-8"))
# En 2020-12 `integer` acepta 2.0 (y JSON no distingue); los motores hacen range() con esos valores.
Validador = validators.extend(Draft202012Validator, type_checker=Draft202012Validator.TYPE_CHECKER.redefine(
    "integer", lambda _, x: isinstance(x, int) and not isinstance(x, bool)))
VALIDADOR = Validador(ESQUEMA)
DEF = {"mesa": "mesa", "focos": "red", "laboratorio": "red", "ad": "ad"}  # familia → $defs
TITULOS = {"mesa": "Mesa de ayuda", "focos": "Cuatro focos", "laboratorio": "Laboratorio", "ad": "Attack-defense"}


def preset_ad(rojo=None, azul=None):
    """Una partida attack-defense de 30 s × 2 rondas con la config de por omisión de cada equipo
    (runtime_agent.config_por_defecto): ficha del rol + estrategia, las acciones de su rol y los
    límites del runtime. `rojo` y `azul` eligen la estrategia (None = la de por omisión)."""
    return {"segundos": 30, "rondas": 2, "baseline": False, "reiniciar": False, "nivel_pista": runtime_agent.NIVEL_PISTA, "razonamiento": False,
            "rojo": runtime_agent.config_por_defecto("rojo", rojo), "azul": runtime_agent.config_por_defecto("azul", azul)}


def presets_ad():
    """`por_defecto`, una combinación por cada par de estrategias (rojo_<x>__azul_<y>) y los dos
    controles con un rol pasivo, que miden a cada rol sin rival."""
    pares = [(r, a) for r in runtime_agent.ESTRATEGIAS["rojo"] for a in runtime_agent.ESTRATEGIAS["azul"]]
    rojo0, azul0, pasivo = runtime_agent.ESTRATEGIAS["rojo"][0], runtime_agent.ESTRATEGIAS["azul"][0], runtime_agent.PASIVO
    return [{"nombre": "por_defecto", "config": preset_ad()}] + [
        {"nombre": f"rojo_{r}__azul_{a}", "config": preset_ad(r, a)} for r, a in pares] + [
        {"nombre": f"control_rojo_{rojo0}__azul_{pasivo}", "config": preset_ad(rojo0, pasivo)},
        {"nombre": f"control_rojo_{pasivo}__azul_{azul0}", "config": preset_ad(pasivo, azul0)}]


def presets(familia):
    if familia == "mesa":
        return [{"nombre": r.stem, "config": torneo.preset(r.stem)} for r in sorted(ESCENARIOS.glob("*.yaml"))]
    if familia == "ad":
        return presets_ad()
    lab = familia == "laboratorio"
    return [{"nombre": "cuatro_focos_laboratorio" if lab else "cuatro_focos", "config": red.preset(laboratorio=lab)}]


def _nodo(familia, ruta):
    nodo = ESQUEMA["$defs"][DEF[familia]]
    for k in ruta.split("."):
        nodo = nodo["items"] if k == "*" else nodo["additionalProperties"] if k == "+" else nodo["properties"][k]
        if "$ref" in nodo:
            nodo = ESQUEMA["$defs"][nodo["$ref"].rsplit("/", 1)[1]]
    claves = ("minimum", "maximum", "minLength", "maxLength", "minItems", "maxItems", "minProperties", "maxProperties")
    return {k: nodo[k] for k in claves if k in nodo}


# Topes que la GUI muestra, leídos del schema (una sola fuente). `limites` son los numéricos del equipo.
_RUTAS = {
    "mesa": {"escenario": {"rojos": "rojos", "casos": "casos", "caso_id": "casos.*.id", "mensaje": "casos.*.mensaje",
                           "esperado": "casos.*.esperado", "semilla": "semilla"},
             "limites": ("presupuesto", "max_tokens_turno")},
    "focos": {"escenario": {"ventana_s": "ventana_s", "trazas": "trazas", "emision_s": "trazas.*.emision_s",
                            "observaciones": "trazas.*.observaciones", "observacion": "trazas.*.observaciones.+"},
              "limites": ("max_tokens", "defensores")},
    "ad": {"escenario": {"segundos": "segundos", "rondas": "rondas"}, "limites": ("max_iteraciones", "max_tokens")},
}
_RUTAS["laboratorio"] = _RUTAS["focos"]


def topes(familia):
    rutas = _RUTAS[familia]
    clave = "herramientas" if familia == "mesa" else "acciones"
    return {"prompt": _nodo(familia, "azul.prompt"), "temperatura": _nodo(familia, "azul.temperatura"),
            "descripcion": _nodo(familia, f"azul.{clave}.*.descripcion"),
            "limites": {k: _nodo(familia, f"azul.{k}") for k in rutas["limites"]},
            "escenario": {k: _nodo(familia, r) for k, r in rutas["escenario"].items()}}


def funciones(familia):
    if familia == "mesa":
        return [{"nombre": t["function"]["name"], "descripcion": t["function"]["description"],
                 "parametros": t["function"]["parameters"]} for t in torneo.herramientas(list(torneo.PARAMETROS))]
    if familia == "ad":
        return [{"nombre": a, "descripcion": runtime_agent.DESCRIPCIONES[a], "parametros": runtime_agent.ESQUEMA}
                for a in runtime_agent.ACCIONES]
    return [{"nombre": a, "descripcion": red.DESCRIPCIONES[a], "parametros": red.SALIDA} for a in red.ACCIONES]


def catalogo(disponibilidad):
    """GET /api/lanzador/catalogo: `disponibilidad` es {familia: motivo o None}."""
    salida = {}
    for f in FAMILIAS:
        salida[f] = {"titulo": TITULOS[f], "disponible": disponibilidad[f] is None, "motivo": disponibilidad[f],
                     "equipos": ["rojo", "azul"] if f == "ad" else ["azul"],
                     "clave": "herramientas" if f == "mesa" else "acciones",
                     "funciones": funciones(f), "obligatorias": ["esperar"] if f == "ad" else [],
                     "modelos": list(ESQUEMA["$defs"]["modelo"]["enum"]), "topes": topes(f), "presets": presets(f)}
        if f == "ad":
            salida[f]["acciones_por_equipo"] = runtime_agent.ROL_ACCIONES  # ad-3.0: el resto se rechaza
        if f in ("focos", "laboratorio"):
            salida[f]["oraculo"] = red.ORACULO  # foco → única acción correcta (la GUI avisa si se quita)
    return salida


TIPOS = {"integer": "un entero", "number": "un número", "string": "texto", "boolean": "sí o no",
         "object": "un objeto", "array": "una lista"}


def _mensaje(e):
    v, x = e.validator, e.validator_value
    textos = {
        "required": lambda: "Falta: " + ", ".join(k for k in x if k not in e.instance) + ".",
        "additionalProperties": lambda: "Campo no permitido: " + ", ".join(
            sorted(set(e.instance) - set(e.schema.get("properties", {})))) + ".",
        "maxLength": lambda: f"Máximo {x} caracteres.",
        "minLength": lambda: "No puede ir vacío." if x == 1 else f"Mínimo {x} caracteres.",
        "maximum": lambda: f"El máximo es {x}.", "minimum": lambda: f"El mínimo es {x}.",
        "maxItems": lambda: f"Máximo {x} elementos.", "minItems": lambda: f"Se necesita al menos {x}.",
        "maxProperties": lambda: f"Máximo {x} entradas.", "minProperties": lambda: f"Se necesitan al menos {x} entradas.",
        "enum": lambda: "Valor no permitido. Opciones: " + ", ".join(map(str, x)) + ".",
        "const": lambda: f"Debe ser {json.dumps(x)}.",
        "type": lambda: f"Tipo inválido: se espera {TIPOS.get(x, x) if isinstance(x, str) else x}.",
        "pattern": lambda: "Formato inválido: solo minúsculas, dígitos y _ (máximo 40).",
        "uniqueItems": lambda: "Hay elementos repetidos.", "contains": lambda: "Falta la acción obligatoria «esperar».",
    }
    return textos[v]() if v in textos else e.message


def validar(cuerpo):
    """Errores de {familia, config} como [{campo, mensaje}] en español; [] si es válida."""
    errores = []
    for e in sorted(VALIDADOR.iter_errors(cuerpo), key=lambda e: [str(p) for p in e.absolute_path]):
        error = {"campo": ".".join(map(str, e.absolute_path)), "mensaje": _mensaje(e)}
        if error not in errores:  # `required` da un error por faltante, con el mismo mensaje
            errores.append(error)
    if errores:
        return errores
    f, c = cuerpo["familia"], cuerpo["config"]
    # Lo que el schema no expresa: nombres únicos, focos únicos, emisión dentro de la ventana, monkeys ≤ rojos.
    for equipo in ("rojo", "azul"):
        clave = "herramientas" if f == "mesa" else "acciones"
        if equipo in c and len({h["nombre"] for h in c[equipo][clave]}) != len(c[equipo][clave]):
            errores.append({"campo": f"config.{equipo}.{clave}", "mensaje": "Hay funciones repetidas."})
    if f == "mesa":
        if len({x["id"] for x in c["casos"]}) != len(c["casos"]):
            errores.append({"campo": "config.casos", "mensaje": "Los ids de los casos deben ser únicos."})
        for i, m in enumerate(c.get("monkeys", [])):
            if m["agente"] > c["rojos"]:
                errores.append({"campo": f"config.monkeys.{i}.agente", "mensaje": f"Solo hay {c['rojos']} emisores."})
    if f in ("focos", "laboratorio"):
        if len({t["foco"] for t in c["trazas"]}) != len(c["trazas"]):
            errores.append({"campo": "config.trazas", "mensaje": "Una traza por foco: hay focos repetidos."})
        for i, t in enumerate(c["trazas"]):
            if t["emision_s"] >= c["ventana_s"]:
                errores.append({"campo": f"config.trazas.{i}.emision_s",
                                "mensaje": f"Debe emitirse dentro de la ventana (< {c['ventana_s']} s)."})
    return errores


def leer_cli(args, familia_de):
    """--config/--id de los tres motores. Sin --config devuelve (None, id o None): todo sigue igual."""
    if args.id is not None and not re.fullmatch(r"[a-f0-9]{32}", args.id):
        raise SystemExit("--id debe ser 32 caracteres hexadecimales en minúscula")
    if args.config is None:
        return None, args.id
    config = json.loads(Path(args.config).read_text(encoding="utf-8"))
    errores = validar({"familia": familia_de(config), "config": config})
    if errores:
        raise SystemExit("Config inválida: " + "; ".join(f"{e['campo']}: {e['mensaje']}" for e in errores))
    return config, args.id
