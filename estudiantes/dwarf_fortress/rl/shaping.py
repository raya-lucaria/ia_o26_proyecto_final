"""Moldeado de recompensa -- vive en el ciclo de entrenamiento, NO en el entorno.

`POLICY_CONTRACT.md` es explicito: "An agent must not modify the primary reward
to suit its algorithm". Por eso nada de esto toca el simulador: transformamos
la recompensa *despues* de recibirla, solo para entrenar, y evaluamos siempre
con la metrica real (dias sobrevividos).

La recompensa nativa es +1 por dia en que todos los enanos originales viven.
Es densa pero no informativa: vale +1 hagas lo que hagas, y toda la senal esta
en *cuando* mueres. El bonus anual y el potencial existen para reubicar ese
credito mas cerca de las decisiones que lo causaron.
"""
from __future__ import annotations

from features import demand_per_dwarf_day
from simlink import DAYS_PER_YEAR


def _buffer_days(obs: dict) -> float:
    """El cuello de botella: el minimo entre reservas de bebida y de comida."""
    d = demand_per_dwarf_day(obs["environment"]["difficulty"])
    alive = max(1, obs["population"]["alive"])
    inv = obs["inventory"]
    drink = obs["storage"]["drink_units_accessible"] / (alive * d)
    food = (inv["FOOD"]["available"] + inv["PLANT"]["available"]) / (alive * d)
    return min(drink, food)


class RewardShaper:
    """Recompensa de entrenamiento = dias + bonus anual + potencial.

    year_bonus : puntos por cada ano de juego (336 dias) completado.
    year_mode  :
      "additive"  -- el bonus se queda. Cambia el objetivo a
                     `dias + bonus * anos`. Simple y es lo que pediste.
                     NO es invariante: reordena preferencias entre
                     distribuciones estocasticas (favorece cruzar la frontera
                     de ano sobre apostar a una cola larga). Eso es justo lo
                     que quieres para asignar credito, pero significa que la
                     politica optima del problema moldeado puede no ser la del
                     problema original. Por eso se evalua con dias crudos.
      "potential" -- el bonus es Phi(s) = year_bonus * anos(s) con
                     Phi(terminal) = 0, o sea potential-based shaping puro
                     (Ng, Harada & Russell 1999). Preserva *demostrablemente*
                     la politica optima; el moldeado neto por episodio
                     telescopa a 0 y solo reubica el credito hacia dentro.
                     Al morir pierdes el potencial acumulado, lo que castiga
                     morir justo despues de cruzar un ano.
    potential_k : escala del potencial sobre reservas (0 = apagado). Tambien
                  potential-based, con Phi(terminal) = 0.
    cap_days    : tope de `_buffer_days` para que acumular 300 dias de cerveza
                  no valga mas que 60 (rendimientos decrecientes reales).
    """

    def __init__(self, year_bonus: float = 200.0, year_mode: str = "additive",
                 potential_k: float = 0.0, cap_days: float = 60.0):
        if year_mode not in ("additive", "potential", "off"):
            raise ValueError("year_mode debe ser additive, potential u off")
        self.year_bonus = float(year_bonus)
        self.year_mode = year_mode
        self.potential_k = float(potential_k)
        self.cap_days = float(cap_days)

    # -- potenciales -------------------------------------------------------
    def _phi_buffer(self, obs: dict) -> float:
        if not self.potential_k:
            return 0.0
        return self.potential_k * min(self.cap_days, _buffer_days(obs))

    def _phi_year(self, obs: dict) -> float:
        if self.year_mode != "potential":
            return 0.0
        return self.year_bonus * (obs["time"]["day"] // DAYS_PER_YEAR)

    def __call__(self, obs: dict, reward: float, next_obs: dict,
                 terminated: bool, truncated: bool) -> float:
        """obs -> next_obs es un paso de `decision_days` dias."""
        shaped = float(reward)

        years_crossed = (next_obs["time"]["day"] // DAYS_PER_YEAR
                         - obs["time"]["day"] // DAYS_PER_YEAR)
        if self.year_mode == "additive":
            shaped += self.year_bonus * years_crossed

        # Terminos potential-based. Phi(terminal) = 0 por el teorema; gamma = 1.
        phi_next = 0.0 if terminated else self._phi_buffer(next_obs) + self._phi_year(next_obs)
        phi_now = self._phi_buffer(obs) + self._phi_year(obs)
        shaped += phi_next - phi_now
        return shaped

    def __repr__(self) -> str:
        return (f"<RewardShaper year={self.year_bonus}/{self.year_mode} "
                f"k={self.potential_k} cap={self.cap_days}>")
