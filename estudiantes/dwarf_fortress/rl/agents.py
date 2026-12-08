"""Agentes tabulares: Q-learning, SARSA y Monte Carlo every-visit.

Dos decisiones no negociables en este entorno, ambas por la forma de la
recompensa (+1 por dia vivo, episodio termina en la primera muerte):

1. gamma = 1. Con r=+1 por paso el retorno descontado (1-gamma^n)/(1-gamma)
   se *satura*: con gamma=0.99 sobrevivir 500 dias vale 99.3 y sobrevivir
   1680 vale 100.0 -- indistinguibles. Sin descuento, Q(s,a) es exactamente
   "dias esperados de vida restante", que ademas es interpretable.

2. `terminated` y `truncated` NO son lo mismo.
     muerte  (terminated) -> objetivo = r, sin bootstrap: el futuro vale 0.
     horizonte (truncated) -> objetivo = r + Q(s',.), CON bootstrap.
   Si tratas el tope del horizonte como muerte, le ensenas que llegar al ano 5
   es tan malo como morir y aprende a no llegar.

Inicializacion optimista: como toda recompensa es positiva, arrancar Q en el
horizonte produce exploracion sistematica casi gratis.
"""
from __future__ import annotations
import pickle
import random
from typing import List, Optional

from actions import ACTION_NAMES, N_ACTIONS


class TabularAgent:
    name = "tabular"

    def __init__(self, n_states: int, n_actions: int = N_ACTIONS, *,
                 optimistic_init: float = 1680.0, alpha: Optional[float] = None,
                 gamma: float = 1.0, seed: int = 0):
        self.n_states = n_states
        self.n_actions = n_actions
        self.gamma = float(gamma)
        self.alpha = alpha            # None -> 1/n(s,a), sin hiperparametro
        self.q = [[float(optimistic_init)] * n_actions for _ in range(n_states)]
        self.counts = [[0] * n_actions for _ in range(n_states)]
        self.rng = random.Random(seed)
        self.epsilon = 1.0
        self.guide_prob = 0.0     # P(explorar con el guia | explorar)
        self.updates = 0

    # -- politica ----------------------------------------------------------
    def greedy(self, state: int, deterministic: bool = False) -> int:
        """Empates: al azar al entrenar (con Q0 optimista ayuda a explorar),
        el de menor indice al evaluar, para que la evaluacion sea reproducible
        sin depender del estado del RNG que dejo el entrenamiento."""
        row = self.q[state]
        best = max(row)
        ties = [i for i, v in enumerate(row) if v == best]
        if len(ties) == 1 or deterministic:
            return ties[0]
        return self.rng.choice(ties)

    def act(self, state: int, explore: bool = True,
            guide_action: Optional[int] = None) -> int:
        """epsilon-greedy, con exploracion guiada opcional.

        Al explorar, con probabilidad `guide_prob` se toma la accion que
        propone un heuristico en vez de una uniforme. Para Q-learning esto es
        legitimo porque es off-policy: aprende el valor de la politica greedy
        sin importar que politica genero los datos. Para SARSA NO es neutral:
        SARSA aprende el valor de la politica de comportamiento, guia incluido.
        """
        if not explore:
            return self.greedy(state, deterministic=True)
        if self.rng.random() < self.epsilon:
            if guide_action is not None and self.rng.random() < self.guide_prob:
                return guide_action
            return self.rng.randrange(self.n_actions)
        return self.greedy(state)

    def _step_size(self, s: int, a: int) -> float:
        self.counts[s][a] += 1
        return self.alpha if self.alpha is not None else 1.0 / self.counts[s][a]

    # -- aprendizaje -------------------------------------------------------
    def update(self, s: int, a: int, r: float, s2: int, a2: Optional[int],
               terminated: bool, truncated: bool) -> None:
        raise NotImplementedError

    def end_episode(self) -> None:
        pass

    def _bootstrap(self, s2: int, a2: Optional[int], terminated: bool) -> float:
        raise NotImplementedError

    # -- persistencia ------------------------------------------------------
    def save(self, path, meta: Optional[dict] = None) -> None:
        with open(path, "wb") as fh:
            pickle.dump({"name": self.name, "q": self.q, "counts": self.counts,
                         "n_states": self.n_states, "n_actions": self.n_actions,
                         "gamma": self.gamma, "meta": meta or {}}, fh)

    @staticmethod
    def load_table(path):
        with open(path, "rb") as fh:
            return pickle.load(fh)

    def coverage(self) -> float:
        seen = sum(1 for row in self.counts for c in row if c)
        return seen / (self.n_states * self.n_actions)


class QLearning(TabularAgent):
    """Off-policy: bootstrapea con max_a' Q(s',a')."""
    name = "qlearning"

    def update(self, s, a, r, s2, a2, terminated, truncated):
        target = r if terminated else r + self.gamma * max(self.q[s2])
        lr = self._step_size(s, a)
        self.q[s][a] += lr * (target - self.q[s][a])
        self.updates += 1


class Sarsa(TabularAgent):
    """On-policy: bootstrapea con la accion que de verdad va a tomar.

    En un problema de supervivencia esto no es un detalle. El entorno es un
    cliff-walking: hay estados donde la politica greedy esta bien pero un solo
    paso exploratorio es fatal ~8 dias despues (sed). Q-learning valora la
    continuacion greedy que no va a seguir y se acerca tranquilo al borde;
    SARSA valora la politica epsilon-greedy real y se mantiene lejos.

    Hipotesis medible: SARSA mantendra colchones de bebida/comida mayores.
    """
    name = "sarsa"

    def update(self, s, a, r, s2, a2, terminated, truncated):
        if terminated or a2 is None:
            target = r
        else:
            target = r + self.gamma * self.q[s2][a2]
        lr = self._step_size(s, a)
        self.q[s][a] += lr * (target - self.q[s][a])
        self.updates += 1


class MonteCarlo(TabularAgent):
    """Every-visit MC: promedia retornos reales, sin bootstrapping.

    Control honesto de si el TD aporta algo: como la recompensa por paso no
    informa, el retorno *es* la longitud del episodio y MC no tiene sesgo de
    bootstrapping. Aviso: con truncacion es sesgado (no completa el retorno
    mas alla del horizonte), al contrario que Q-learning/SARSA.
    """
    name = "montecarlo"

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._traj: List[tuple] = []

    def update(self, s, a, r, s2, a2, terminated, truncated):
        self._traj.append((s, a, float(r)))

    def end_episode(self):
        g = 0.0
        for s, a, r in reversed(self._traj):
            g = r + self.gamma * g
            lr = self._step_size(s, a)
            self.q[s][a] += lr * (g - self.q[s][a])
            self.updates += 1
        self._traj.clear()


AGENTS = {"qlearning": QLearning, "sarsa": Sarsa, "montecarlo": MonteCarlo}


def action_name(i: int) -> str:
    return ACTION_NAMES[i]
