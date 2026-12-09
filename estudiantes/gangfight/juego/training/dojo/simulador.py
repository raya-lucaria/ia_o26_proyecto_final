"""Arranca los simuladores de Unity (Runtime/Dojo) y habla con ellos por un socket local."""

import json
import os
from pathlib import Path
import socket
import struct
import subprocess

import numpy as np

RAIZ = Path(__file__).resolve().parents[2]
JUGADOR = RAIZ / "builds/macOS-training/GangFight.app/Contents/MacOS/GangFight"
ESCENARIOS = "plataforma,coliseo,azotea,trajineras,templo,cenote,volcan,barranca,itam"
MAGIA = 0x4F4A4F44


def politica_onnx(nombre):
    assets = RAIZ / "Assets/GangFight"
    activa = assets / "Resources/Policies" / f"{nombre}.onnx"
    archivada = assets / "Editor/ArchivedPolicies" / f"{nombre}.onnx"
    return archivada if not activa.is_file() and archivada.is_file() else activa


class Simulador:
    def __init__(self, servidor, indice, args, carpeta):
        puerto = servidor.getsockname()[1]
        comando = [str(args.jugador), "-batchmode", "-nographics", "-logFile", str(carpeta / f"simulador-{indice}.log"),
                   "-job-worker-count", "0", "--gf-mode", "dojo", "--gf-arenas", str(args.arenas),
                   "--gf-dojo-port", str(puerto), "--gf-seed", str(args.semilla * 100 + indice),
                   "--gf-dojo-stages", args.escenarios, "--gf-dojo-fighters", args.luchadores, "--gf-timeout", str(args.limite)]
        with open(os.devnull, "w") as nada:
            self.proceso = subprocess.Popen(["/usr/bin/nice", "-n", "8", *comando], stdout=nada, stderr=nada)
        servidor.settimeout(120)
        self.canal, _ = servidor.accept()
        self.canal.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        self.canal.settimeout(300)
        self.lector = self.canal.makefile("rb", buffering=1 << 20)

    def enviar(self, plan, pesos):
        texto = json.dumps(plan).encode()
        self.canal.sendall(struct.pack("<ii", MAGIA, len(texto)) + texto + pesos)

    def leer(self, cuenta, tipo):
        datos = self.lector.read(cuenta * 4)
        if len(datos) != cuenta * 4:
            raise ConnectionError("El simulador se cerró.")
        return np.frombuffer(datos, dtype=tipo)

    def recibir(self):
        magia, pasos, asientos, filas, entradas, largo = self.leer(6, "<i4")
        assert magia == MAGIA
        informe = json.loads(self.lector.read(largo))
        return dict(
            pasos=pasos, asientos=asientos, informe=informe,
            obs=self.leer(filas * entradas, "<f4").reshape(filas, entradas),
            paso=self.leer(filas, "<i4"), asiento=self.leer(filas, "<i4"),
            rumbo=self.leer(filas, "<i4"), botones=self.leer(filas, "<i4"), log=self.leer(filas, "<f4"),
            premio=self.leer(pasos * asientos, "<f4").reshape(pasos, asientos),
            fin=self.leer(pasos * asientos, "<f4").reshape(pasos, asientos),
        )

    def cerrar(self):
        try:
            self.proceso.wait(timeout=10)
        except subprocess.TimeoutExpired:
            self.proceso.terminate()
