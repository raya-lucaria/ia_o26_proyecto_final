"""Entrena a Jaguar con PPO y autojuego, usando el simulador rápido de Unity (Runtime/Dojo).

Es iteración de políticas (clase 3 de Markov) con redes en lugar de tablas:
1. EVALUAR la política actual: el crítico aprende V(s) con los retornos de las peleas.
2. MEJORARLA: el actor sube la probabilidad de las acciones que salieron mejor de lo que V(s) esperaba.
Se repite miles de veces. La explicación completa está en docs/Jaguar.md.
"""

import argparse
import json
import math
import os
from pathlib import Path
import random
import socket
import time

import numpy as np
import torch

from red import BOTONES, RUMBOS, SALIDAS, Adam, Red, con_inercia, empacar, matrices_onnx, probabilidades
from simulador import JUGADOR, RAIZ, Simulador

ENTRADAS = 343          # lo que escribe Senses.cs
NOQUEADO = 70           # posición de «estoy noqueado» en la entrada: ahí las acciones no hacen nada

# Rivales fijos: los bots del juego y las redes densas que ya tenía el equipo.
BOTS = ("brawler:3", "brawler:2", "genetic:Duelo", "genetic:Grupo", "edge", "chase", "passive", "random")
VIEJAS = ("V4/OZY_NN", "V4/NN18860266", "V4/NN_V4_10M", "V5/NN_V5_10M")


class Liga:
    """Guarda versiones anteriores y reparte rivales: más peso a quien más le gana a la versión actual."""

    def __init__(self, carpeta, args):
        self.carpeta = carpeta
        self.carpeta.mkdir(exist_ok=True)
        self.fijos, self.pasadas, self.gana = [], [], {}
        self.enfasis = set(args.enfasis)
        for rol in () if args.sin_fijos else BOTS:
            self.fijos.append(dict(id=rol, tipo="bot", archivo=rol))
        for nombre in () if args.sin_fijos else VIEJAS:
            ruta = self.carpeta / (nombre.split("/")[1] + ".bin")
            ruta.write_bytes(empacar(matrices_onnx(RAIZ / f"Assets/GangFight/Resources/Policies/{nombre}.onnx")))
            self.fijos.append(dict(id=nombre.split("/")[1], tipo="vieja", archivo=str(ruta)))
        for ruta in args.liga:
            self.pasadas.append(dict(id=Path(ruta).stem, tipo="red", archivo=str(Path(ruta).resolve())))

    def guardar(self, nombre, pesos):
        ruta = self.carpeta / f"{nombre}.bin"
        ruta.write_bytes(pesos)
        # Un cazador de puntos débiles (--sin-fijos) solo pelea contra su presa, no contra versiones de sí mismo.
        if self.fijos:
            self.pasadas.append(dict(id=nombre, tipo="red", archivo=str(ruta)))

    def peso(self, rival):
        # Un rival al que ya se le gana siempre enseña poco, pero nunca desaparece. Los de --enfasis salen 4 veces más.
        return ((1 - self.gana.get(rival["id"], .5)) ** 2 + .03) * (4 if rival["id"] in self.enfasis else 1)

    def elegir(self, pasadas, fijos):
        elegidos = []
        for grupo, cuantos, parte in ((self.pasadas, pasadas, .6), (self.fijos, fijos, .4)):
            if not grupo or not cuantos:
                continue
            pesos = [self.peso(r) for r in grupo]
            unicos = {r["id"]: r for r in random.choices(grupo, pesos, k=cuantos)}
            elegidos += [dict(r, peso=parte * self.peso(r)) for r in unicos.values()]
        return elegidos

    def anotar(self, informe):
        for clave, rondas in informe.items():
            if clave.startswith("liga/") and clave.endswith("/rondas") and rondas > 0:
                rival = clave[5:-7]
                tasa = informe.get(f"liga/{rival}/gana", 0) / rondas
                paso = 1 - .97 ** rondas
                self.gana[rival] = self.gana.get(rival, .5) * (1 - paso) + tasa * paso


def ventajas(datos, valores, gamma, lam):
    """Ventaja generalizada (GAE): cuánto mejor salió cada decisión de lo que esperaba el crítico."""
    pasos, asientos = datos["pasos"], datos["asientos"]
    v = np.zeros((pasos + 1, asientos), dtype=np.float32)
    v[datos["paso"], datos["asiento"]] = valores
    adv = np.zeros((pasos, asientos), dtype=np.float32)
    acumulada = np.zeros(asientos, dtype=np.float32)
    for t in range(pasos - 1, -1, -1):
        sigue = 1 - datos["fin"][t]
        # Error de Bellman: r + γ V(s') − V(s)
        delta = datos["premio"][t] + gamma * v[t + 1] * sigue - v[t]
        acumulada = delta + gamma * lam * sigue * acumulada
        adv[t] = acumulada
    reales = datos["paso"] < pasos
    ventaja = adv[datos["paso"][reales], datos["asiento"][reales]]
    return reales, ventaja, ventaja + valores[reales]


def evaluar(critico, obs, lote, aparato):
    """V(s) de todas las filas, en bloques del mismo tamaño."""
    partes = []
    for desde in range(0, len(obs), lote):
        bloque = obs[desde:desde + lote]
        if len(bloque) < lote:
            bloque = np.concatenate([bloque, np.zeros((lote - len(bloque), obs.shape[1]), np.float32)])
        partes.append(critico(torch.from_numpy(bloque).to(aparato)).squeeze(1))
    return torch.cat(partes).cpu().numpy()[:len(obs)]


class Estandar:
    """Media y varianza acumuladas de cada entrada."""

    def __init__(self, entradas):
        self.n, self.media, self.m2 = 1e-3, np.zeros(entradas), np.zeros(entradas)

    def sumar(self, x):
        n, media, varianza = len(x), x.mean(0), x.var(0)
        n = min(n, len(x))
        total = self.n + n
        salto = media - self.media
        self.m2 = self.m2 + varianza * n + salto ** 2 * self.n * n / total
        self.media = self.media + salto * n / total
        self.n = total

    def poner(self, *redes):
        desviacion = np.sqrt(self.m2 / self.n + .04)
        for red in redes:
            red.media.copy_(torch.as_tensor(self.media, dtype=torch.float32))
            red.desviacion.copy_(torch.as_tensor(desviacion, dtype=torch.float32))


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("salida", type=Path)
    cli.add_argument("--jugador", type=Path, default=JUGADOR)
    cli.add_argument("--procesos", type=int, default=4)
    cli.add_argument("--arenas", type=int, default=48)
    cli.add_argument("--pasos", type=int, default=64)
    cli.add_argument("--minutos", type=float, default=10)
    cli.add_argument("--escenarios", default="plataforma")
    cli.add_argument("--luchadores", default="2")
    cli.add_argument("--limite", type=float, default=60, help="segundos simulados antes de cortar la ronda")
    cli.add_argument("--ancho", type=int, default=512)
    cli.add_argument("--semilla", type=int, default=41)
    cli.add_argument("--lr", type=float, default=3e-4)
    cli.add_argument("--lr-final", type=float)
    cli.add_argument("--epocas", type=int, default=2)
    cli.add_argument("--lote", type=int, default=4096)
    cli.add_argument("--gamma", type=float, default=.995)
    cli.add_argument("--lam", type=float, default=.95)
    cli.add_argument("--recorte", type=float, default=.2)
    cli.add_argument("--entropia", type=float, default=.01)
    cli.add_argument("--entropia-final", type=float)
    cli.add_argument("--freno", type=float, default=.03, help="KL máxima por tanda antes de dejar de repasar los datos")
    cli.add_argument("--espejo", type=float, default=.6)
    cli.add_argument("--ventaja", type=float, default=.1)
    cli.add_argument("--reflejos", type=int, default=0,
                     help="decisiones que tardan en cumplirse sus órdenes: 6 son 240 ms, el tiempo de reacción de una persona")
    cli.add_argument("--premios", default="{}", help="JSON con golpe, ko, remate, combo, tablas")
    cli.add_argument("--premios-final", default="{}", help="JSON; los premios se acercan a estos valores durante la corrida")
    cli.add_argument("--desde", type=Path, help="punto de control del que se parte (fine-tuning)")
    cli.add_argument("--reiniciar", action="store_true", help="con --desde: usa los pesos, pero empieza de cero el optimizador")
    cli.add_argument("--lora", type=int, default=0, help="rango: congela la red de --desde y entrena solo un adaptador LoRA")
    cli.add_argument("--sin-fijos", action="store_true", help="la liga son solo las redes de --liga (para buscar sus puntos débiles)")
    cli.add_argument("--liga", nargs="*", default=[], help="redes .bin de corridas anteriores")
    cli.add_argument("--enfasis", nargs="*", default=[], help="rivales que salen 4 veces más, por su nombre: NN_V4_10M NN_V5_10M")
    cli.add_argument("--dispositivo", default="mps")
    args = cli.parse_args()
    args.salida = args.salida.resolve()     # Unity arranca en otra carpeta

    args.salida.mkdir(parents=True, exist_ok=True)
    (args.salida / "argumentos.json").write_text(json.dumps({k: str(v) for k, v in vars(args).items()}, indent=1))
    random.seed(args.semilla)
    np.random.seed(args.semilla)
    torch.manual_seed(args.semilla)
    aparato = torch.device(args.dispositivo)

    servidor = socket.create_server(("127.0.0.1", 0))
    sims = [Simulador(servidor, i, args, args.salida) for i in range(args.procesos)]
    liga = Liga(args.salida / "liga", args)
    punto = torch.load(args.desde, map_location="cpu") if args.desde else None
    premios = dict(peligro=.5, golpe=0., ko=0., remate=.1, combo=.25, variedad=0., cadena=0., lejos=0., iniciativa=0., caida=0., sucia=0., tablas=-.5,
                   vuelo=0., malabar=0.)
    premios.update(json.loads(args.premios))
    finales = dict(premios, **json.loads(args.premios_final))

    actor = Red(ENTRADAS, SALIDAS, args.ancho, ganancia=.01).to(aparato)
    critico = Red(ENTRADAS, 1, args.ancho).to(aparato)
    with torch.no_grad():
        # Al principio casi no pulsa botones; apretarlos todos al azar solo hace ruido.
        actor.capas[-1].bias[RUMBOS:] = torch.tensor([-2, 0, 0, -.5, -1.5, -1.5, -2.])
    estandar = Estandar(ENTRADAS)
    if punto:
        if "A.0" in punto["actor"]:
            actor.agregar_lora(punto["actor"]["A.0"].shape[0])
            actor.to(aparato)
        actor.load_state_dict(punto["actor"])
        critico.load_state_dict(punto["critico"])
        estandar.n, estandar.media, estandar.m2 = punto["estandar"]
    if args.lora:
        if not punto:
            cli.error("--lora parte de una red ya entrenada: usa --desde.")
        actor.agregar_lora(args.lora)
        actor.to(aparato)
    optim = Adam([*actor.aprendibles(), *critico.aprendibles()], args.lr)
    if punto and not args.reiniciar and not args.lora:
        optim.cargar(punto["optim"])

    pesos = empacar(actor.matrices())
    inicio = time.time()
    decisiones = punto["decisiones"] if punto else 0
    base = decisiones
    vuelta, ultimo, tramo = 0, inicio, {}
    plan = {}
    rivales = [liga.elegir(3, 3) for _ in sims]

    def planear(avance):
        mezcla = {k: premios[k] + (finales[k] - premios[k]) * avance for k in premios}
        return dict(pasos=args.pasos, espejo=args.espejo, ventaja=args.ventaja, reflejos=args.reflejos,
                    premios=dict(mezcla, gamma=args.gamma))

    plan = planear(0)
    for sim, grupo in zip(sims, rivales):
        sim.enviar(dict(plan, liga=grupo), pesos)

    registro = open(args.salida / "curva.jsonl", "a")
    siguiente_foto = inicio + 60
    try:
        while True:
            avance = min(1, (time.time() - inicio) / (args.minutos * 60))
            espera = time.time()
            tandas = [sim.recibir() for sim in sims]
            espera = time.time() - espera
            fin = avance >= 1
            if vuelta % 20 == 19:
                rivales = [liga.elegir(3, 3) for _ in sims]
            plan = planear(avance)
            for sim, grupo in zip(sims, rivales):
                # Los simuladores siguen peleando con la última red mientras aquí se entrena la siguiente.
                sim.enviar(dict(plan, liga=grupo, parar=fin), pesos)

            with torch.no_grad():
                partes = []
                for datos in tandas:
                    estandar.sumar(datos["obs"][::4])
                    for clave, valor in datos["informe"].items():
                        tramo[clave] = tramo.get(clave, 0) + valor
                    liga.anotar(datos["informe"])
                # La escala de las entradas se ajusta al principio y después casi no se mueve.
                if (vuelta < 100 or vuelta % 20 == 0) and not args.lora:
                    estandar.poner(actor, critico)
                obs = np.concatenate([d["obs"] for d in tandas])
                valores = evaluar(critico, obs, args.lote, aparato)
                desde = 0
                for datos in tandas:
                    n = len(datos["obs"])
                    reales, ventaja, retorno = ventajas(datos, valores[desde:desde + n], args.gamma, args.lam)
                    partes.append((np.nonzero(reales)[0] + desde, datos["rumbo"][reales], datos["botones"][reales],
                                   datos["log"][reales], ventaja, retorno))
                    desde += n
                indice, rumbo, botones, log_antes, ventaja, retorno = (np.concatenate(c) for c in zip(*partes))
                obs = obs[indice]
                rumbo = rumbo.astype(np.int64)
                botones = ((botones[:, None] >> np.arange(BOTONES)) & 1).astype(np.float32)
                despierto = (obs[:, NOQUEADO] < .5).astype(np.float32)
                # Qué parte del resultado final ya sabía anticipar el crítico (1 = todo, 0 = nada).
                explicado = 1 - ventaja.var() / (retorno.var() + 1e-8)
                ventaja = (ventaja - ventaja.mean()) / (ventaja.std() + 1e-6)

            n = len(obs)
            lr = args.lr + ((args.lr_final or args.lr) - args.lr) * avance
            peso_entropia = args.entropia + ((args.entropia_final if args.entropia_final is not None else args.entropia) - args.entropia) * avance
            optim.lr = lr
            sumas = torch.zeros(5, device=aparato)
            lotes = 0
            columnas = (obs, rumbo, botones, log_antes, ventaja, retorno, despierto)
            for _ in range(args.epocas):
                orden = np.random.permutation(n)
                # Lotes siempre del mismo tamaño: la GPU recompila sus operaciones cuando cambia la forma de los datos.
                for inicio_lote in range(0, n - args.lote + 1, args.lote):
                    i = orden[inicio_lote:inicio_lote + args.lote]
                    x, r, b, antes, a, meta, activo = (torch.from_numpy(c[i]).to(aparato) for c in columnas)
                    log, entropia = probabilidades(con_inercia(actor(x), x), r, b)
                    cambio = log - antes
                    razon = cambio.exp()
                    # PPO: mejorar, pero sin alejarse más de ±recorte de la política que juntó los datos.
                    mejora = torch.minimum(razon * a, razon.clamp(1 - args.recorte, 1 + args.recorte) * a)
                    total = activo.sum().clamp(min=1)
                    perdida_actor = -(mejora * activo).sum() / total
                    duda = (entropia * activo).sum() / total
                    perdida_critico = (critico(x).squeeze(1) - meta).pow(2).mean()
                    perdida = perdida_actor + .5 * perdida_critico - peso_entropia * duda
                    optim.limpiar()
                    perdida.backward()
                    optim.paso()
                    lotes += 1
                    with torch.no_grad():
                        sumas += torch.stack([perdida_actor.detach(), perdida_critico.detach(), duda.detach(),
                                              (((razon - 1) - cambio) * activo).sum().detach() / total,
                                              ((razon - 1).abs() > args.recorte).float().mean()])
                # Freno: si la política ya se alejó demasiado de la que juntó los datos, basta de repasarlos.
                if args.freno and float(sumas[3]) / max(lotes, 1) > args.freno:
                    break
            pesos = empacar(actor.matrices())
            decisiones += n
            vuelta += 1
            tramo["_vueltas"] = tramo.get("_vueltas", 0) + 1
            tramo["_espera"] = tramo.get("_espera", 0) + espera
            tramo["_n"] = tramo.get("_n", 0) + n
            medias = [*(sumas / max(lotes, 1)).tolist(), float(explicado)]
            for nombre, valor in zip(("actor", "critico", "entropia", "kl", "recortadas", "explicado"), medias):
                tramo["_" + nombre] = tramo.get("_" + nombre, 0) + valor

            ahora = time.time()
            if ahora - ultimo >= 20 or fin:
                v = tramo["_vueltas"]
                rondas = max(1, tramo.get("duelo/rondas", 0) + tramo.get("grupo/rondas", 0))
                asientos = max(1, tramo.get("duelo/asientos", 0) + tramo.get("grupo/asientos", 0))
                por = lambda k: (tramo.get("duelo/" + k, 0) + tramo.get("grupo/" + k, 0))
                fila = dict(
                    minutos=round((ahora - inicio) / 60, 2), decisiones=decisiones,
                    por_segundo=round(tramo["_n"] / (ahora - ultimo)), espera=round(tramo["_espera"] / (ahora - ultimo), 2),
                    critico=round(tramo["_critico"] / v, 4), explicado=round(tramo["_explicado"] / v, 3), entropia=round(tramo["_entropia"] / v, 3),
                    kl=round(tramo["_kl"] / v, 4), recortadas=round(tramo["_recortadas"] / v, 3),
                    segundos=round(por("segundos") / rondas, 2), sin_ganador=round(por("sin_ganador") / rondas, 3),
                    distancia=round(por("distancia") / max(1, por("decisiones")), 2),
                    quieto=round(por("quieto") / max(1, por("decisiones")), 3),
                    limpias=round(por("limpias") / max(1, por("victorias")), 3),
                    golpes=round(por("golpes") / asientos, 2), ko=round(por("ko") / asientos, 3),
                    combos3=round(por("combos3") / asientos, 3), mejor_combo=round(por("mejor_combo") / asientos, 2),
                    alzadas=round(por("alzadas") / asientos, 3), lanzamientos=round(por("lanzamientos") / asientos, 3),
                    remates=round(por("remates") / asientos, 3), variados=round(por("variados") / asientos, 3),
                    vuelos=round(por("vuelos") / asientos, 3), malabares=round(por("malabares") / asientos, 3),
                    solas=round(por("solas") / asientos, 3),
                    liga={k: round(x, 2) for k, x in sorted(liga.gana.items())},
                    escenarios={k.split("/")[1]: round(tramo.get(k[:-6] + "gana", 0) / x, 2)
                                for k, x in tramo.items() if k.startswith("escenario/") and k.endswith("/rondas") and x})
                registro.write(json.dumps(fila) + "\n")
                registro.flush()
                fijos = [liga.gana[r["id"]] for r in liga.fijos if r["id"] in liga.gana]
                print(f"{fila['minutos']:6.1f} min  {decisiones / 1e6:7.2f} M  {fila['por_segundo']:6d}/s  H={fila['entropia']:.2f} "
                      f"kl={fila['kl']:.3f} V={fila['explicado']:.2f} ronda={fila['segundos']:.1f}s dist={fila['distancia']:.1f} quieto={fila['quieto']:.2f} limpias={fila['limpias']:.2f} golpes={fila['golpes']:.1f} ko={fila['ko']:.2f} "
                      f"combos={fila['combos3']:.2f} cadena={fila['mejor_combo']:.1f} var={fila['variados']:.2f} vuelos={fila['vuelos']:.2f} malab={fila['malabares']:.2f} lanza={fila['lanzamientos']:.2f} remata={fila['remates']:.2f} "
                      f"fijos={np.mean(fijos) if fijos else 0:.2f} difícil={liga.gana.get('brawler:3', 0):.2f}", flush=True)
                ultimo, tramo = ahora, {}
            if ahora >= siguiente_foto or fin:
                siguiente_foto = ahora + 180
                nombre = f"{(decisiones) / 1e6:07.1f}M"
                liga.guardar(nombre, pesos)
                estado = dict(actor=actor.state_dict(), critico=critico.state_dict(), optim=optim.estado(),
                              estandar=(estandar.n, estandar.media, estandar.m2), decisiones=decisiones, vuelta=vuelta,
                              gana=liga.gana)
                torch.save(estado, args.salida / "punto.tmp")
                os.replace(args.salida / "punto.tmp", args.salida / "punto.pt")
            if fin:
                break
    finally:
        for sim in sims:
            sim.cerrar()
    print(f"LISTO {decisiones - base} decisiones en {(time.time() - inicio) / 60:.1f} min")


if __name__ == "__main__":
    main()
