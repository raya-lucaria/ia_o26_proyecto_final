# Uso: make entorno && make pruebas; make demo abre la demo en http://localhost:8000/web/
PY = .venv/bin/python

entorno:
	python3 -m venv .venv && $(PY) -m pip install -r requirements-dev.txt

pruebas:
	$(PY) -m pytest -q
	node --test tests/web/*.test.mjs

demo:
	@echo "Abre http://localhost:8000/web/ (necesita modelos/pesos.json y modelos/hand_landmarker.task)"
	python3 -m http.server 8000 --bind 127.0.0.1

publicar-demo:
	PYTHONPATH=src $(PY) -m lsm.publicar_demo

revisar-demo:
	PYTHONPATH=src $(PY) -m lsm.revisar_demo --salida resultados/revision_demo_publica.json

modelos:
	PYTHONPATH=src python3 -m lsm.descargar_modelos

docker:
	docker compose up --build

resumen:
	PYTHONPATH=src $(PY) -m lsm.palabras.resumir_resultados

.PHONY: entorno pruebas demo publicar-demo revisar-demo modelos resumen docker
