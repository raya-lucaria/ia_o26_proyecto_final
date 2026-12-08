# Recuperación segura de la optimización en Windows

Este procedimiento corresponde al experimento parcial cuyo manifiesto fija:

- commit: `922cfd51d7f93a4214d5033156637e869ad33306`;
- huella de estrategia: `bfdeda3f48560dc71939113dea0f590dbad340c2c3a44a76de75d2cd5321f9eb`;
- 6,500 configuraciones solicitadas, 20 candidatas para validación y horizonte
  de 168 días.

No se debe reanudar este experimento desde el `HEAD` documental posterior. El
optimizador comprueba tanto el commit como la huella de bytes y debe conservar
esas verificaciones.

## Diagnóstico del `PermissionError`

Los archivos originales no son de sólo lectura y sus ACL conceden control
total a la usuaria. `best_development.json.tmp` tiene exactamente el mismo
SHA-256 que `best_development.json`; por tanto, la serialización terminó y el
fallo ocurrió exclusivamente al reemplazar el destino.

En una copia se reprodujo el mismo `PermissionError: [WinError 5]` manteniendo
abierto el destino sin compartir permiso de borrado. El `.tmp` quedó pendiente,
igual que en el fallo real. Después de liberar el archivo, el mismo
`write_json_atomic` funcionó, eliminó el temporal y conservó el hash del
contenido. Esto hace que un bloqueo exclusivo o transitorio por editor,
previsualizador, antivirus, indexador o sincronizador sea la explicación más
consistente. La evidencia no permite identificar cuál proceso concreto lo
mantuvo abierto.

## Procedimiento recomendado

1. Confirmar que no exista ningún proceso `python`, `python3` o `py` del
   optimizador.
2. Conservar intacto el directorio original y trabajar con una copia completa
   en una ruta local no sincronizada. No borrar el `.tmp`: una escritura
   posterior correcta lo reemplaza y elimina de forma natural.
3. Cerrar editores, paneles de previsualización o programas que tengan abiertos
   los JSON de la copia.
4. Ejecutar el código desde un worktree desprendido en el commit exacto.
5. Comprobar commit y huella antes de usar `--resume`.

Desde la raíz del repositorio:

```powershell
$repo = (git rev-parse --show-toplevel).Trim()
$resumeCode = Join-Path $env:TEMP 'heuristic_resume_922cfd5'
$resumeResults = Join-Path $env:LOCALAPPDATA 'dwarf_heuristic_resume\nightly'
$originalResults = Join-Path $repo 'estudiantes\dwarf_fortress\strategies\heuristic\results\nightly'

git worktree add --detach $resumeCode 922cfd51d7f93a4214d5033156637e869ad33306
New-Item -ItemType Directory -Path $resumeResults -Force | Out-Null
Get-ChildItem -LiteralPath $originalResults -File | Copy-Item -Destination $resumeResults

Set-Location (Join-Path $resumeCode 'estudiantes\dwarf_fortress')
git -c core.autocrlf=false checkout-index -a -f
$env:PYTHONDONTWRITEBYTECODE = '1'
$env:PYTHONPATH = "$PWD;$PWD\simulator"

py -3.12 -B -c "from strategies.heuristic.optimize import _git_commit,_strategy_source_sha256; print(_git_commit()); print(_strategy_source_sha256())"
```

La salida debe ser exactamente:

```text
922cfd51d7f93a4214d5033156637e869ad33306
bfdeda3f48560dc71939113dea0f590dbad340c2c3a44a76de75d2cd5321f9eb
```

La normalización con `checkout-index` es necesaria en esta máquina: un checkout
normal convirtió LF a CRLF y produjo correctamente una discrepancia de huella.
No se modifica el contenido lógico ni se desactiva la verificación.

Sólo cuando ambas líneas coincidan, se puede continuar **la copia** sin empezar
de cero:

```powershell
py -3.12 -B -m strategies.heuristic.optimize `
  --output $resumeResults `
  --max-configurations 6500 `
  --max-hours 5 `
  --validation-top-k 20 `
  --validation-reserve-minutes 15 `
  --resume
```

Este comando no se ejecutó durante la publicación. No deben ejecutarse dos
optimizadores a la vez. Al terminar o detenerse, primero se vuelve a crear una
copia estable y después se regenera la evidencia con
`analysis/analyze_partial.py`. La prueba final continúa reservada.

## Cambio de código propuesto para experimentos futuros

Para futuras ejecuciones conviene que `write_json_atomic` reintente de forma
acotada `os.replace` ante los errores transitorios de compartición de Windows,
con espera incremental y manteniendo el `.tmp` si agota los intentos. También
conviene calcular la huella sobre bytes canónicos del repositorio o registrar
explícitamente el modo de finales de línea.

Ese cambio no se implementó aquí. Modificar `evaluation.py` cambiaría la huella
del experimento existente y haría que la reanudación fuera rechazada, como debe
ocurrir. Debe versionarse para una ejecución nueva, con un manifiesto nuevo y
pruebas específicas de destino bloqueado, reintento y fallo persistente.
