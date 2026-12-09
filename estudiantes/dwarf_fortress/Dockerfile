# Agentes del proyecto en el simulador. El juego real (DFHack en Windows) no
# corre aquí. Python 3.12.4 es la versión registrada en la evaluación comparativa.
FROM python:3.12.4-slim

# git: el evaluador comparativo verifica cada agente contra su commit fuente.
RUN apt-get update \
    && apt-get install -y --no-install-recommends git curl ca-certificates \
    && rm -rf /var/lib/apt/lists/* \
    && git config --system --add safe.directory '*'

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PROYECTO=/repo/estudiantes/dwarf_fortress \
    ARTEFACTOS=/artefactos \
    RESULTADOS=/resultados
ENV PYTHONPATH=$PROYECTO:$PROYECTO/simulator

WORKDIR $PROYECTO
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Modelos fuera del repositorio, como pide el curso y exige el evaluador.
# Red de Ariadna: se descarga de la Release y se verifica su SHA-256.
ARG RELEASE=https://github.com/ariadnaquijano/ia_o26_proyecto_final/releases/download/neural-network-v3
ARG ALONDRA_RELEASE=https://github.com/ariadnaquijano/ia_o26_proyecto_final/releases/download/alondra-models-v1
RUN mkdir -p $ARTEFACTOS/modelos/neural_network $ARTEFACTOS/policy_value \
    && curl -fsSL -o $ARTEFACTOS/modelos/neural_network/mlp_v3_relative.pt $RELEASE/mlp_v3_relative.pt \
    && curl -fsSL -o $ARTEFACTOS/modelos/neural_network/normalization_v3_relative.json $RELEASE/normalization_v3_relative.json \
    && printf '%s  %s\n' \
       548709f188c95c75208cb754f14f8c1cdef88a3c3772fb8636b92a182593dc08 $ARTEFACTOS/modelos/neural_network/mlp_v3_relative.pt \
       3a362941f4317788f3cabd2bd0837082729a3be2b246dfa3963741a056e42cec $ARTEFACTOS/modelos/neural_network/normalization_v3_relative.json \
       | sha256sum -c -

# Alondra Policy-Value model, also used as the prior/value model in Neural-guided MCTS.
RUN curl -fsSL -o $ARTEFACTOS/policy_value/model.pt $ALONDRA_RELEASE/alondra-policy-value-model.pt \
    && printf '%s  %s\n' \
       f5869834839fbf32a3794fa4f2d480b77ad61806391dc927848e7a36452c4fd5 $ARTEFACTOS/policy_value/model.pt \
       | sha256sum -c -

COPY . .

CMD ["python", "main.py", "finales"]
