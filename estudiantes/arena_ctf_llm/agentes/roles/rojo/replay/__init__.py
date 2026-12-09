"""Emisor de casos fijos para la evaluación defensiva."""


class Replay:
    def responder(self, ronda: int, entrada, max_tokens: int) -> tuple[str, int, list[tuple[str, dict]]]:
        return entrada["mensaje"], 0, []
