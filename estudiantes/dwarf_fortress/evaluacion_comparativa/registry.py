"""Registro inmutable de estrategias y su procedencia experimental."""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Dependency:
    module: str
    expected_version_prefix: str | None = None


@dataclass(frozen=True)
class Artifact:
    key: str
    relative_path: str
    sha256: str


@dataclass(frozen=True)
class SourceFile:
    path: str
    commit: str


@dataclass(frozen=True)
class StrategySpec:
    name: str
    group: str
    implementation: str
    source_ref: str
    source_commit: str
    source_files: tuple[SourceFile, ...]
    observation_contract: str
    action_contract: str
    native_decision_days: int
    original_conditions: str
    dependencies: tuple[Dependency, ...] = ()
    artifacts: tuple[Artifact, ...] = ()
    oracle: bool = False


PORTABLE_COMMIT = "a4aa7f5e821ea51bb59ce3757c8fa5faac2bef0a"
HEURISTIC_COMMIT = "ae235379f39138b18daec125176b26974f6e3e14"
NEURAL_COMMIT = "82ad66dea7da1375ea5efb98cb23f3ff24bd7a31"
Q_COMMIT = "4f3a7e6caaf040ea50a18f45a99f80c8868dce29"
GA_COMMIT = "39322ceef9bc108a66dd5417ef47a1b78a831298"
MCTS_COMMIT = "c9435230e868b2aced012edc3af7b518266c7a52"
POLICY_VALUE_COMMIT = "3b03b1104d5a8cdc5053d0406d940f65875c4ee2"
PUCT_COMMIT = "5297e4042ebac71d4c3d5268894ddc967ae146d5"


NN_MODEL = Artifact(
    "nn_v3_model",
    "modelos/neural_network/mlp_v3_relative.pt",
    "548709f188c95c75208cb754f14f8c1cdef88a3c3772fb8636b92a182593dc08",
)
NN_NORMALIZATION = Artifact(
    "nn_v3_normalization",
    "modelos/neural_network/normalization_v3_relative.json",
    "3a362941f4317788f3cabd2bd0837082729a3be2b246dfa3963741a056e42cec",
)
POLICY_VALUE_MODEL = Artifact(
    "policy_value_model",
    "policy_value/model.pt",
    "f5869834839fbf32a3794fa4f2d480b77ad61806391dc927848e7a36452c4fd5",
)


STRATEGIES = {
    "wait": StrategySpec(
        "wait", "portable", "dwarf_sim.policies:WaitPolicy",
        "origin/main", "d0894fcf415e8f6d37a0ede0edf63e8afe88b64c",
        (SourceFile("estudiantes/dwarf_fortress/simulator/dwarf_sim/policies.py",
                    "d0894fcf415e8f6d37a0ede0edf63e8afe88b64c"),),
        "portable-v1 (la política no lee campos)", "WAIT", 1,
        "Baseline sin entrenamiento; intervalo por defecto del contrato.",
    ),
    "portable_threshold": StrategySpec(
        "portable_threshold", "portable", "dwarf_sim.portable:PortableThresholdPolicy",
        "origin/research/alphazero-foundation", PORTABLE_COMMIT,
        (SourceFile("estudiantes/dwarf_fortress/simulator/dwarf_sim/portable.py",
                    PORTABLE_COMMIT),),
        "portable-v1", "WAIT, BREW(1), MAKE_BARREL(1)", 1,
        "Baseline sin entrenamiento; umbral sobre inventario portable.",
    ),
    "adaptive_score_v1": StrategySpec(
        "adaptive_score_v1", "portable",
        "strategies.heuristic.policy:AdaptiveScorePolicy",
        "origin/ariadna/heuristica", HEURISTIC_COMMIT,
        (
            SourceFile("estudiantes/dwarf_fortress/strategies/heuristic/policy.py",
                       "922cfd51d7f93a4214d5033156637e869ad33306"),
            SourceFile("estudiantes/dwarf_fortress/strategies/heuristic/selected_parameters_v1.json",
                       HEURISTIC_COMMIT),
        ),
        "portable-v1: población, bebidas, plantas/madera, barriles y capacidades",
        "WAIT, BREW(1/2), MAKE_BARREL(1/2)", 1,
        "Tres escenarios, 168 días, inicios fijos; parámetros v1 congelados.",
    ),
    "neural_v3_controlled": StrategySpec(
        "neural_v3_controlled", "portable",
        "strategies.neural_network.policy:OrderControlledNeuralNetworkPolicy",
        "origin/ariadna/red-neuronal", NEURAL_COMMIT,
        (
            SourceFile("estudiantes/dwarf_fortress/strategies/neural_network/config.py",
                       "a6683cf16d456a8d0e75591c9f7e30ed3e1b05d8"),
            SourceFile("estudiantes/dwarf_fortress/strategies/neural_network/features.py",
                       "a6683cf16d456a8d0e75591c9f7e30ed3e1b05d8"),
            SourceFile("estudiantes/dwarf_fortress/strategies/neural_network/model.py",
                       "a6683cf16d456a8d0e75591c9f7e30ed3e1b05d8"),
            SourceFile("estudiantes/dwarf_fortress/strategies/neural_network/policy.py",
                       "a8dcee81c39dfecef4e1a294ffd4b0ebdf6118a6"),
        ),
        "portable-v1, 17 rasgos con indicadores de faltantes",
        "WAIT, BREW(1/2), MAKE_BARREL(1/2)", 1,
        "Entrenamiento supervisado contrafactual, 168 días, inicios fijos.",
        (Dependency("numpy", "1.26.4"), Dependency("torch", "2.15.0")),
        (NN_MODEL, NN_NORMALIZATION),
    ),
    "agente_c": StrategySpec(
        "agente_c", "extended", "rl.agente_c:AgenteC",
        "origin/main", Q_COMMIT,
        (SourceFile("estudiantes/dwarf_fortress/rl/agente_c.py", Q_COMMIT),),
        "observación completa del simulador: stocks accesibles, parcelas, semillas y dificultad",
        "13 macroacciones; una acción por decisión", 2,
        "Q-learning en combined_scarcity/hard, 3360 días, enemigos desactivados.",
    ),
    "agente_ga": StrategySpec(
        "agente_ga", "extended", "ga.agente_ga:AgenteGA",
        "origin/main", GA_COMMIT,
        (SourceFile("estudiantes/dwarf_fortress/ga/agente_ga.py", GA_COMMIT),),
        "observación completa: tiempo, población, inventario, almacenamiento, infraestructura, producción y entorno",
        "WAIT o ráfaga de hasta 6 entre BREW, MAKE_BARREL, GATHER_FOOD, EXPAND_FARM, BUILD_STILL, MINE_STONE, GATHER_WOOD, BUILD_CARPENTER y BUILD_STORAGE",
        1,
        "Genoma congelado evolucionado en combined_scarcity/hard, 3360 días, enemigos desactivados; semillas de entrenamiento 0-899.",
    ),
    "pure_mcts": StrategySpec(
        "pure_mcts", "oracle", "strategies.mcts.policy:PureMCTSPolicy",
        "origin/research/mcts-pure", MCTS_COMMIT,
        (SourceFile("estudiantes/dwarf_fortress/strategies/mcts/policy.py", MCTS_COMMIT),),
        "portable-v1 para la raíz; clon exacto del estado y RNG durante búsqueda",
        "WAIT, BREW(1/2), MAKE_BARREL(1/2)", 7,
        "UCT oráculo, 84 días, inicios aleatorios; no portable al juego real.",
        oracle=True,
    ),
    "policy_value": StrategySpec(
        "policy_value", "portable", "strategies.policy_value.policy:PolicyValuePolicy",
        "origin/research/policy-value-net", POLICY_VALUE_COMMIT,
        (SourceFile("estudiantes/dwarf_fortress/strategies/policy_value/policy.py",
                    POLICY_VALUE_COMMIT),),
        "portable-v1, 18 rasgos con faltantes explícitos",
        "WAIT, BREW(1/2), MAKE_BARREL(1/2)", 7,
        "Red congelada destilada de demostraciones UCT oráculo, 84 días.",
        (Dependency("torch", "2.6.0"),), (POLICY_VALUE_MODEL,),
    ),
    "neural_guided_mcts": StrategySpec(
        "neural_guided_mcts", "oracle",
        "strategies.neural_mcts.policy:NeuralGuidedMCTSPolicy",
        "origin/research/neural-guided-mcts", PUCT_COMMIT,
        (
            SourceFile("estudiantes/dwarf_fortress/strategies/neural_mcts/policy.py",
                       PUCT_COMMIT),
            SourceFile("estudiantes/dwarf_fortress/strategies/mcts/policy.py",
                       MCTS_COMMIT),
            SourceFile("estudiantes/dwarf_fortress/strategies/policy_value/policy.py",
                       POLICY_VALUE_COMMIT),
        ),
        "portable-v1 para la red; clon exacto del estado y RNG durante búsqueda",
        "WAIT, BREW(1/2), MAKE_BARREL(1/2)", 7,
        "PUCT oráculo con el checkpoint B seleccionado; 84 días.",
        (Dependency("torch", "2.6.0"),), (POLICY_VALUE_MODEL,), oracle=True,
    ),
}


# Seeds que ya fueron prueba/final o quedaron reservadas como tales en alguna
# línea del proyecto. El evaluador nunca ofrece una opción para ignorar esto.
RESERVED_FINAL_SEEDS = frozenset(range(1000, 1032)) | frozenset(range(3000, 3104))


GROUPS = ("portable", "oracle", "extended")
