# Operación del sandbox. `make help` lista los comandos.
ifeq ($(OS),Windows_NT)
SHELL := C:/Program Files/Git/bin/bash.exe
else
SHELL := /bin/bash
endif
COMPOSE ?= docker compose
MODELO_HF ?= Qwen/Qwen3-30B-A3B-Instruct-2507-FP8

.PHONY: help preflight modelos up down restart ps logs verificar humo config limpiar

help:  ## Lista los comandos
	@grep -E '^[a-z]+:.*##' $(MAKEFILE_LIST) | awk -F':.*## ' '{printf "  %-10s %s\n", $$1, $$2}'

preflight:  ## Revisa GPU, Docker, memoria y disco del host
ifeq ($(OS),Windows_NT)
	@powershell.exe -NoProfile -Command "& ([ScriptBlock]::Create((Get-Content scripts/preflight.ps1 -Raw)))"
else
	@bash scripts/preflight.sh
endif

modelos:  ## Baja los pesos de Qwen a modelos/red y modelos/blue
	@bash scripts/descargar_modelos.sh "$(MODELO_HF)"

config:  ## Valida compose.yaml
	@$(COMPOSE) config -q && echo "compose.yaml válido"

up: config  ## Levanta el sandbox en segundo plano
	@$(COMPOSE) up -d --build
	@$(COMPOSE) ps

down:  ## Apaga el sandbox (conserva volúmenes)
	@$(COMPOSE) down

restart: down up  ## Reinicia el sandbox

ps:  ## Estado de los servicios
	@$(COMPOSE) ps

logs:  ## Sigue los logs (make logs S=vllm-red)
	@$(COMPOSE) logs -f --tail=100 $(S)

verificar:  ## Pruebas de aislamiento de red desde la arena
	@$(COMPOSE) run --rm verificador

humo:  ## Una llamada real a cada modelo a través del proxy
	@bash scripts/humo.sh

limpiar:  ## Apaga y borra volúmenes (no borra modelos/)
	@$(COMPOSE) down -v

.PHONY: escenarios partida partidas test exportar

escenarios:
	@$(COMPOSE) run --build --rm --no-deps orquestador python -m orquestador.torneo validar

partida:
	@$(COMPOSE) run --build --rm orquestador python -m orquestador.torneo jugar "$(E)"

partidas:
	@$(COMPOSE) exec -T panel python -c 'import json,panel; print(json.dumps(panel.partidas(), indent=2))'

test:
	@$(COMPOSE) run --build --rm --no-deps orquestador python -m pytest -p no:cacheprovider pruebas_arena.py pruebas_red.py pruebas_lanzador.py ctf_ad/test_runtime.py

exportar:
	@mkdir -p web/public/data
	@for recurso in estado escenarios partidas; do curl -fsS "http://$${TS_IP:-127.0.0.1}:8000/api/$$recurso" -o "web/public/data/$$recurso.json" || exit; done

.PHONY: partida-red

partida-red:
	@$(COMPOSE) run --build --rm --no-deps orquestador python -m orquestador.red jugar
