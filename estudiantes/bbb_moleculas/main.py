"""App web: pega un SMILES y mira si el modelo cree que atraviesa la barrera.

    python main.py        # http://localhost:8000

Rutas: `/` (página; acepta `?smiles=`) y `/api/prediccion?smiles=` (JSON).
Sólo biblioteca estándar para el servidor; el cálculo está en `app/prediccion.py`.
"""
import json
import sys
import traceback
from html import escape
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, quote, urlsplit

from app.prediccion import Predictor, SmilesInvalido, dibujar_svg

PUERTO = 8000

EJEMPLOS = [
    ("Cafeína", "CN1C=NC2=C1C(=O)N(C(=O)N2C)C"),
    ("Diazepam", "CN1C(=O)CN=C(c2ccccc2)c2cc(Cl)ccc21"),
    ("Dopamina", "NCCc1ccc(O)c(O)c1"),
    ("Atenolol", "CC(C)NCC(O)COc1ccc(CC(N)=O)cc1"),
    ("Glucosa", "OCC1OC(O)C(O)C(O)C1O"),
]

ESTILO = """
:root { color-scheme: light; }
* { box-sizing: border-box; }
body { margin: 0; background: #f5f6f4; color: #1d2723; font: 16px/1.5 system-ui, sans-serif; }
main { max-width: 900px; margin: 0 auto; padding: 32px 20px 48px; }
h1 { font-size: 1.7rem; line-height: 1.2; margin: 0 0 8px; }
h2 { font-size: 1.4rem; margin: 0 0 4px; }
p { margin: 0 0 12px; }
a { color: #0b5d4b; }
code { overflow-wrap: anywhere; }
label { display: block; font-weight: 600; margin: 24px 0 6px; }
.fila { display: flex; gap: 8px; }
input { flex: 1; min-width: 0; padding: 11px 12px; border: 1px solid #7d8a84; border-radius: 6px;
        font: 1rem ui-monospace, Consolas, monospace; background: #fff; color: inherit; }
button { padding: 11px 20px; border: 0; border-radius: 6px; background: #0b5d4b; color: #fff;
         font: inherit; font-weight: 600; cursor: pointer; }
input:focus-visible, button:focus-visible, a:focus-visible { outline: 3px solid #e0a526; outline-offset: 2px; }
.ejemplos { margin: 10px 0 28px; display: flex; flex-wrap: wrap; gap: 4px 16px; }
.resultado { display: grid; grid-template-columns: 1fr 1fr; gap: 28px; background: #fff;
             border: 1px solid #d5dad7; border-radius: 8px; padding: 24px; }
.resultado svg { width: 100%; height: auto; }
dl { margin: 16px 0 0; }
dt { font-weight: 600; }
dd { margin: 0 0 14px; }
dd strong { font-size: 1.3rem; font-variant-numeric: tabular-nums; }
.nota { color: #4b5852; font-size: .9rem; }
.error { background: #fdeeee; border: 1px solid #b3372f; border-radius: 8px; padding: 14px 18px; }
.aviso { margin-top: 28px; padding-top: 16px; border-top: 1px solid #c9d0cc; font-size: .92rem; }
@media (max-width: 680px) { .resultado { grid-template-columns: 1fr; } }
"""


def bloque_resultado(r: dict) -> str:
    veredicto = "Predicción: atraviesa (BBB+)" if r["atraviesa"] else "Predicción: no atraviesa (BBB−)"
    modelos = " · ".join(f"{p:.2f}" for p in r["por_modelo"])
    votos = sum(p >= r["umbral"] for p in r["por_modelo"])
    notas = ""
    if r["estandarizada"]:
        notas += (
            '<p class="nota">La molécula se estandarizó como las de entrenamiento (fragmento '
            "mayor, sin carga, tautómero canónico). Se dibuja y se predice esa forma.</p>"
        )
    if r["etiqueta_b3db"] is not None:
        etiqueta = "BBB+" if r["etiqueta_b3db"] else "BBB−"
        notas += (
            f'<p class="nota">Esta molécula <b>está en B3DB</b>, etiquetada {etiqueta}. Cuatro de '
            "los cinco modelos la vieron al entrenar, así que acertarla no prueba que el modelo "
            "generalice.</p>"
        )
    return f"""
<section class="resultado" aria-live="polite">
  <div>{dibujar_svg(r["smiles"])}
    <p class="nota"><code>{escape(r["smiles"])}</code></p>{notas}</div>
  <div><h2>{veredicto}</h2>
    <dl>
      <dt>Probabilidad media de atravesar</dt>
      <dd><strong>{r["probabilidad"]:.2f}</strong>
        <div class="nota">Se predice BBB+ desde {r["umbral"]:.2f}, la media de los umbrales que el
        benchmark eligió en entrenamiento. Lo superan {votos} de los 5 modelos.</div></dd>
      <dt>Desviación entre los 5 modelos</dt>
      <dd><strong>± {r["desviacion"]:.3f}</strong>
        <div class="nota">Cada modelo: {modelos}. Mide cuánto discrepan; no es un intervalo de
        confianza.</div></dd>
      <dt>Similitud máxima con B3DB (Tanimoto)</dt>
      <dd><strong>{r["similitud_maxima"]:.2f}</strong>
        <div class="nota">Como contexto: en test, la mediana bajo Butina es ~0.49. La más
        parecida es <code>{escape(r["vecino"])}</code></div></dd>
    </dl></div>
</section>"""


def pagina(smiles: str = "", contenido: str = "") -> str:
    ejemplos = "".join(
        f'<a href="/?smiles={quote(s, safe="")}">{escape(n)}</a>' for n, s in EJEMPLOS
    )
    return f"""<!DOCTYPE html>
<html lang="es"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>¿Atraviesa la barrera hematoencefálica?</title><style>{ESTILO}</style></head>
<body><main>
<h1>¿Atraviesa la barrera hematoencefálica?</h1>
<p>Pega el SMILES de una molécula para verla dibujada y obtener la predicción del modelo.</p>
<form action="/" method="get">
  <label for="smiles">SMILES</label>
  <div class="fila"><input id="smiles" name="smiles" value="{escape(smiles)}" required
    autocomplete="off" autocapitalize="off" spellcheck="false" placeholder="CCO">
  <button>Predecir</button></div>
</form>
<nav class="ejemplos" aria-label="Ejemplos"><span>Ejemplos:</span>{ejemplos}</nav>
{contenido}
<p class="aviso"><b>Demo académica, no apta para uso clínico.</b> Entrenada en B3DB, sin validación
externa. Modelo: regresión logística sobre ECFP4; ROC-AUC 0.890 ± 0.027 entre los cinco folds por
cluster (de 0.850 a 0.915).</p>
</main></body></html>"""


def crear_manejador(predictor: Predictor):
    class Manejador(BaseHTTPRequestHandler):
        def do_GET(self):
            url = urlsplit(self.path)
            if url.path not in ("/", "/api/prediccion"):
                return self.responder(404, pagina(contenido='<p class="error">Esa página no existe.</p>'))
            api = url.path != "/"
            consulta = parse_qs(url.query, keep_blank_values=True)
            smiles = consulta.get("smiles", [""])[0]
            if not api and "smiles" not in consulta:
                return self.responder(200, pagina())
            try:
                r = predictor.predecir(smiles)
                cuerpo = r if api else pagina(smiles, bloque_resultado(r))
                estado = 200
            except SmilesInvalido as e:
                estado, mensaje = 400, str(e)
            except Exception:  # la traza va al log del servidor, nunca a la página
                traceback.print_exc(file=sys.stderr)
                estado, mensaje = 500, "No se pudo calcular la predicción de esa molécula."
            if estado != 200:
                cuerpo = {"error": mensaje} if api else pagina(
                    smiles, f'<p class="error" role="alert">{escape(mensaje)}</p>'
                )
            self.responder(estado, cuerpo)

        def responder(self, estado: int, cuerpo):
            tipo = "text/html"
            if isinstance(cuerpo, dict):
                cuerpo, tipo = json.dumps(cuerpo, ensure_ascii=False), "application/json"
            datos = cuerpo.encode("utf-8", errors="replace")
            self.send_response(estado)
            self.send_header("Content-Type", f"{tipo}; charset=utf-8")
            self.send_header("Content-Length", str(len(datos)))
            self.end_headers()
            self.wfile.write(datos)

    return Manejador


if __name__ == "__main__":
    print("Cargando modelos y huellas de entrenamiento...", flush=True)
    manejador = crear_manejador(Predictor())
    print(f"Sirviendo en http://localhost:{PUERTO}", flush=True)
    ThreadingHTTPServer(("0.0.0.0", PUERTO), manejador).serve_forever()
