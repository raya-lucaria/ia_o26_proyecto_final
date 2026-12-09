"""Memoria de preferencias: Genevieve aprende de las DECISIONES de cada artista (Paso 28).

La idea (y por qué encaja con la tesis):
    Lo que Genevieve aprende de una artista no vive escondido en un modelo de IA,
    sino en REGLAS ESCRITAS que ella puede leer, corregir y borrar: "prefiere cortes
    en el ritmo", "nada de texto largo sobre la obra". Así el aprendizaje queda tan
    explícito y comprobable como los límites del perfil.

Cómo aprende:
    1. Si rechaza una propuesta y dice por qué, ese motivo queda como SUGERENCIA.
    2. Durante un trabajo, el modelo puede proponer una sugerencia cuando la artista
       expresa un gusto que parece durar (remember_preference).
    3. Ella también puede escribir sus reglas a mano.
    Una sugerencia NO se usa hasta que la artista la confirma. Las reglas confirmadas
    entran a cada trabajo nuevo como instrucciones.

Qué NO hace: no entrena ningún modelo, no usa los píxeles ni el audio de la obra y
no se comparte entre artistas. Desde el Paso 53 empieza ACTIVADA (antes, apagada): sin
memoria, Genevieve no mejora con el uso. La artista la ve en su perfil y la apaga con un botón;
si la apaga, queda apagada (y learning.py tampoco usa nada).
Vive en su carpeta (preferencias.json): se descarga y se borra con su cuenta.
"""

from __future__ import annotations

import json
import secrets
from dataclasses import asdict, dataclass
from datetime import datetime, timezone

from genevieve.workspace import Workspace

FILE_NAME = "preferencias.json"
# Topes: pocas reglas claras valen más que muchas; y nada de textos enormes en el contexto.
MAX_RULES = 20
MAX_SUGGESTIONS = 10
MAX_TEXT = 200
# Sin archivo todavía (cuenta nueva o que nunca tocó el interruptor): activada. Si ella la
# apaga, se guarda enabled=false y se respeta. Un archivo dañado vuelve a Memory() (apagada):
# ante la duda, no aprender.
DEFAULT_ENABLED = True


@dataclass(frozen=True)
class Preference:
    id: str
    text: str
    source: str        # "rechazo", "genevieve", "artista" o "métricas" (Paso 53)
    created_at: str


@dataclass(frozen=True)
class Memory:
    enabled: bool = False
    rules: tuple[Preference, ...] = ()        # confirmadas: se usan
    suggestions: tuple[Preference, ...] = ()  # esperan a que la artista decida

    @property
    def active(self) -> tuple[str, ...]:
        """Las reglas que entran a los trabajos (ninguna si está apagada)."""
        return tuple(p.text for p in self.rules) if self.enabled else ()


def _path(workspace: Workspace):
    return workspace.root / FILE_NAME


def load(workspace: Workspace) -> Memory:
    path = _path(workspace)
    if not path.exists():
        return Memory(enabled=DEFAULT_ENABLED)  # Cuenta nueva: activada (Paso 53).
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return Memory(enabled=bool(data.get("enabled")),
                      rules=tuple(Preference(**p) for p in data.get("rules", [])),
                      suggestions=tuple(Preference(**p) for p in data.get("suggestions", [])))
    except (ValueError, TypeError, KeyError):
        return Memory()  # Un archivo dañado no debe tumbar la app: se empieza de cero.


def _save(workspace: Workspace, memory: Memory) -> Memory:
    workspace.root.mkdir(parents=True, exist_ok=True)
    data = {"enabled": memory.enabled, "rules": [asdict(p) for p in memory.rules],
            "suggestions": [asdict(p) for p in memory.suggestions]}
    _path(workspace).write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    return memory


def clean_text(text: str | None) -> str:
    """Una línea, sin espacios de más y con un largo razonable."""
    return " ".join((text or "").split())[:MAX_TEXT]


def _new(text: str, source: str) -> Preference:
    return Preference(id="PREF-" + secrets.token_hex(4), text=text, source=source,
                      created_at=datetime.now(timezone.utc).isoformat(timespec="seconds"))


def _known(memory: Memory, text: str) -> bool:
    lowered = text.lower()
    return any(p.text.lower() == lowered for p in (*memory.rules, *memory.suggestions))


def set_enabled(workspace: Workspace, enabled: bool) -> Memory:
    memory = load(workspace)
    return _save(workspace, Memory(enabled=enabled, rules=memory.rules, suggestions=memory.suggestions))


def suggest(workspace: Workspace, text: str | None, source: str) -> Preference | None:
    """Agrega una sugerencia (si está activada, el texto no está vacío ni repetido y cabe)."""
    memory = load(workspace)
    text = clean_text(text)
    if not memory.enabled or not text or _known(memory, text) or len(memory.suggestions) >= MAX_SUGGESTIONS:
        return None
    preference = _new(text, source)
    _save(workspace, Memory(memory.enabled, memory.rules, memory.suggestions + (preference,)))
    return preference


def add_rule(workspace: Workspace, text: str | None) -> Preference | None:
    """Una regla escrita por la artista: se usa de inmediato."""
    memory = load(workspace)
    text = clean_text(text)
    if not text or _known(memory, text) or len(memory.rules) >= MAX_RULES:
        return None
    preference = _new(text, "artista")
    _save(workspace, Memory(memory.enabled, memory.rules + (preference,), memory.suggestions))
    return preference


def accept(workspace: Workspace, preference_id: str) -> bool:
    """La artista confirma una sugerencia: pasa a ser regla."""
    memory = load(workspace)
    found = next((p for p in memory.suggestions if p.id == preference_id), None)
    if found is None or len(memory.rules) >= MAX_RULES:
        return False
    _save(workspace, Memory(memory.enabled, memory.rules + (found,),
                            tuple(p for p in memory.suggestions if p.id != preference_id)))
    return True


def forget(workspace: Workspace, preference_id: str) -> bool:
    """Borra una regla o descarta una sugerencia."""
    memory = load(workspace)
    rules = tuple(p for p in memory.rules if p.id != preference_id)
    suggestions = tuple(p for p in memory.suggestions if p.id != preference_id)
    if len(rules) == len(memory.rules) and len(suggestions) == len(memory.suggestions):
        return False
    _save(workspace, Memory(memory.enabled, rules, suggestions))
    return True
