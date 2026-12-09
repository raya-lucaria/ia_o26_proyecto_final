# Verificación de publicación — 2026-12-08

- Inventario original: 230 tareas de compatibilidad, 1578 trayectorias físicas
  simuladas y 4728 registros de supervivencia; todos los checkpoints estaban en
  estado `complete` o `pilot_complete` según su protocolo.
- Respaldo: 48/48 archivos, 16,978,046 bytes y cero diferencias SHA-256 en
  `C:\Users\Ariadna Quijano\ProyectosIA\ia_o26_result_backups\v2c_calibracion_real_20261208`.
- Pruebas pertinentes: 33. En la primera invocación, 31 pasaron y dos pruebas
  de automatización chocaron exclusivamente con permisos del directorio temporal
  restringido de Windows; ambas se repitieron con un temporal autorizado y
  pasaron. No se conservaron resultados de prueba.
- Políticas congeladas: `policy.py`, `selected_parameters_v1.json`,
  `final_v2c.py` y `v2c_final_parameters.json` no presentan diferencias contra
  `origin/ariadna/heuristica-v2`. Los SHA-256 están en
  `generated/policy_hashes.csv`.
- Paquete: 54 archivos manifestados, aproximadamente 2.15 MB; archivo mayor
  997,728 bytes; cero archivos mayores de 5 MiB, cero rutas prohibidas y total
  inferior a 50 MiB.
- Validador oficial: `Todo en orden`. Único aviso no bloqueante: el equipo tiene
  tres personas y debe estar acordado con el profesor.
- `diagnostics/advance.ps1` permanece modificado localmente por trabajo ajeno y
  está excluido expresamente de la lista de publicación.

