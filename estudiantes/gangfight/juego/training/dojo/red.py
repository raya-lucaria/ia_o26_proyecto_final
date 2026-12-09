"""La red Jaguar en PyTorch y el formato con el que viaja al simulador.

La red es una composición de funciones, como en la clase 1 de aprendizaje profundo:

    z1 = W1 x + b1      a1 = swish(z1)
    z2 = W2 a1 + b2     a2 = swish(z2)
    z3 = W3 a2 + b3     a3 = swish(z3)
    salida = W4 a3 + b4

swish(z) = z * sigmoide(z): se parece a ReLU pero sin esquina, y es la que ya usaban las redes del equipo.

Hay dos redes con la misma forma:
- el ACTOR da 16 números: 9 para el rumbo (softmax) y 7 para los botones (una sigmoide cada uno);
- el CRÍTICO da 1 número: cuánto espera ganar desde aquí, V(s).
"""

import io
import math
import struct

import numpy as np
import torch
from torch import nn

RUMBOS, BOTONES = 9, 7
SALIDAS = RUMBOS + BOTONES


class Red(nn.Module):
    def __init__(self, entradas, salidas, ancho=512, ocultas=3, ganancia=1.0):
        super().__init__()
        medidas = [entradas] + [ancho] * ocultas + [salidas]
        self.capas = nn.ModuleList(nn.Linear(a, b) for a, b in zip(medidas, medidas[1:]))
        for capa in self.capas[:-1]:
            nn.init.orthogonal_(capa.weight, 2 ** .5)
            nn.init.zeros_(capa.bias)
        nn.init.orthogonal_(self.capas[-1].weight, ganancia)
        nn.init.zeros_(self.capas[-1].bias)
        # Estandarizar la entrada: (x - media) / desviación, con lo que se ha visto hasta ahora.
        self.register_buffer("media", torch.zeros(entradas))
        self.register_buffer("desviacion", torch.ones(entradas))
        self.A = self.B = None

    def agregar_lora(self, rango, alfa=None):
        """Fine-tuning con LoRA: W = W0 + (alfa / rango) · B·A. Los W0 se congelan y solo se entrenan A y B.

        B empieza en cero, así que al inicio la red juega exactamente igual que la original.
        """
        self.escala = (alfa or rango) / rango
        self.A = nn.ParameterList(nn.Parameter(torch.randn(rango, c.in_features) / math.sqrt(c.in_features)) for c in self.capas)
        self.B = nn.ParameterList(nn.Parameter(torch.zeros(c.out_features, rango)) for c in self.capas)
        for capa in self.capas:
            capa.requires_grad_(False)

    def aprendibles(self):
        return [p for p in self.parameters() if p.requires_grad]

    def forward(self, x):
        x = (x - self.media) / self.desviacion
        for i, capa in enumerate(self.capas):
            z = capa(x)
            if self.A is not None:
                z = z + (x @ self.A[i].T) @ self.B[i].T * self.escala
            x = nn.functional.silu(z) if i + 1 < len(self.capas) else z
        return x

    def matrices(self, perilla=1.0):
        """Pesos y sesgos con la estandarización ya metida en la primera capa. La perilla λ dosifica el LoRA."""
        pares = []
        for i, capa in enumerate(self.capas):
            pesos = capa.weight.detach()
            if self.A is not None:
                pesos = pesos + perilla * self.escala * (self.B[i] @ self.A[i]).detach()
            pares.append((pesos.cpu().numpy().copy(), capa.bias.detach().cpu().numpy().copy()))
        media, desviacion = self.media.cpu().numpy(), self.desviacion.cpu().numpy()
        pesos, sesgos = pares[0]
        pares[0] = pesos / desviacion, sesgos - (pesos / desviacion) @ media
        return pares


def empacar(matrices):
    """Bytes que lee DojoNetwork.cs: número de capas y, por capa, salidas, entradas, pesos y sesgos."""
    salida = io.BytesIO()
    salida.write(struct.pack("<i", len(matrices)))
    for pesos, sesgos in matrices:
        salida.write(struct.pack("<ii", *pesos.shape))
        salida.write(np.ascontiguousarray(pesos, dtype="<f4").tobytes())
        salida.write(np.ascontiguousarray(sesgos, dtype="<f4").tobytes())
    return salida.getvalue()


def matrices_onnx(ruta):
    """Las capas de una red densa del equipo (OZY_NN, NN_V4...), con sus ocho ramas de acción pegadas en una sola salida."""
    import onnx
    from onnx import numpy_helper

    valores = {t.name: numpy_helper.to_array(t) for t in onnx.load(str(ruta)).graph.initializer}
    cuerpo = [(valores[f"network_body._body_endoder.seq_layers.{i}.weight"],
               valores[f"network_body._body_endoder.seq_layers.{i}.bias"]) for i in (0, 2, 4)]
    ramas = [(valores[f"action_model._discrete_distribution.branches.{i}.weight"],
              valores[f"action_model._discrete_distribution.branches.{i}.bias"]) for i in range(8)]
    return cuerpo + [(np.concatenate([w for w, _ in ramas]), np.concatenate([b for _, b in ramas]))]


# Inercia de los dedos (la misma cuenta que Senses.AddInertia): en qué lugar de la entrada está lo que ya venía haciendo.
ULTIMO_RUMBO, SOSTENIDOS = 91, 93
INERCIA_RUMBO, INERCIA_BOTON = 2.5, (0, 2, 2, 2.5, 0, 0, 1.5)
# (x + 1) * 3 + (z + 1) -> rumbo 0..8, con x y z en -1, 0, 1
BRUJULA = (6, 7, 8, 5, 0, 1, 4, 3, 2)


def con_inercia(salida, obs):
    lugar = ((obs[:, ULTIMO_RUMBO].round() + 1) * 3 + obs[:, ULTIMO_RUMBO + 1].round() + 1).long()
    anterior = torch.tensor(BRUJULA, device=obs.device)[lugar]
    empuje = nn.functional.one_hot(anterior, RUMBOS) * INERCIA_RUMBO
    sostiene = obs[:, SOSTENIDOS:SOSTENIDOS + BOTONES] * 2 - 1
    return salida + torch.cat([empuje, sostiene * torch.tensor(INERCIA_BOTON, device=obs.device)], 1)


def probabilidades(salida, rumbo, botones):
    """log π(a|s) de la acción tomada y la entropía de la política (cuánto duda)."""
    log_rumbo = torch.log_softmax(salida[:, :RUMBOS], -1)
    z = salida[:, RUMBOS:]
    # Bernoulli: log p si se pulsó, log(1-p) si no.
    log_boton = -nn.functional.softplus(torch.where(botones > .5, -z, z))
    log = log_rumbo.gather(1, rumbo[:, None]).squeeze(1) + log_boton.sum(1)
    p = torch.sigmoid(z)
    entropia = -(log_rumbo.exp() * log_rumbo).sum(1) + (nn.functional.softplus(z) - p * z).sum(1)
    return log, entropia


class Adam:
    """Adam escrito a mano sobre un solo vector con todos los parámetros (Deep Learning Book, algoritmo 8.7).

    Junta los pesos de varias redes en un vector. Así la GPU hace pocas operaciones grandes en lugar de muchas chicas.
    """

    def __init__(self, parametros, lr, tope=.5):
        self.parametros = list(parametros)
        self.lr, self.tope, self.t = lr, tope, 0
        total = sum(p.numel() for p in self.parametros)
        aparato = self.parametros[0].device
        self.pesos = torch.empty(total, device=aparato)
        self.gradiente = torch.zeros(total, device=aparato)
        self.m, self.v = torch.zeros(total, device=aparato), torch.zeros(total, device=aparato)
        desde = 0
        for p in self.parametros:
            hasta = desde + p.numel()
            self.pesos[desde:hasta] = p.data.reshape(-1)
            p.data = self.pesos[desde:hasta].view_as(p)
            p.grad = self.gradiente[desde:hasta].view_as(p)
            desde = hasta

    def limpiar(self):
        self.gradiente.zero_()

    @torch.no_grad()
    def paso(self):
        g = self.gradiente
        # Recorte del gradiente: si su norma pasa del tope, se encoge sin cambiar su dirección.
        g.mul_((self.tope / (g.norm() + 1e-6)).clamp(max=1))
        self.t += 1
        # Promedios móviles del gradiente (momentum) y de su cuadrado (escala de cada peso).
        self.m.mul_(.9).add_(g, alpha=.1)
        self.v.mul_(.999).addcmul_(g, g, value=.001)
        escala = math.sqrt(1 - .999 ** self.t) / (1 - .9 ** self.t)
        self.pesos.addcdiv_(self.m, self.v.sqrt().add_(1e-5), value=-self.lr * escala)

    def estado(self):
        return dict(t=self.t, m=self.m.cpu(), v=self.v.cpu())

    def cargar(self, estado):
        self.t = estado["t"]
        self.m.copy_(estado["m"])
        self.v.copy_(estado["v"])
