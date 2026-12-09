GD RL — actualización experimental strict_protocol_v1 + planner

Solo niveles locales/offline. No modifica la red de 280 entradas, los checkpoints ni los simuladores gd_cubo/gd_modos. No subir a GitHub hasta validar en Windows.

Instalación: cerrar GD, guardar copia de main.cpp, gd_env.py, train_rl.py, train_bc_real.py. Copiar los archivos de este paquete a bot_geometry_dash respetando las rutas. Ejecutar python -m unittest -v test_gd_update. Recompilar Geode (SDK 6.1), confirmar instalación de la nueva compilación. El protocolo requiere Sync ON, Auto Restart OFF, Time Scale 1.0, port 5555, lookahead 600, max objects 24. No usar bridge_check.py antiguo con auto restart OFF porque no responde a estados terminales.

Prueba primera: nivel B local, python -u diagnose_gd_v4.py --policies idle adaptive80 planner --episodes 2 --min-win-x 800 --output "$HOME\GD-Training\logs\strict_B.csv"
Solo si pasa la prueba de infraestructura, ejecutar planner en D/E/F/G/H, cada uno con archivo distinto y --episodes 3. No entrenar PPO hasta validar resets y victorias.

El planificador es experimental: cubo normal, velocidad reportada .9, suelo y=105, picos estáticos con rectángulos reportados 6x12. Modelo de salto a partir de level_D.csv: dx=1.29825, y(k)-105=2.4912*k-0.0243*k^2, 103 pasos. Colisión aproximada: |x-centro|<=18.5 e incremento de altura<22. Estos dos parámetros son hipótesis, no hitboxes exactas. Opciones --half-width y --clearance para experimentos controlados posteriores. No garantiza solución real ni admite plataformas, orbes, otros modos o velocidades. NO_PLAN señala falta de camino bajo el modelo o geometría no admitida, no imposibilidad física demostrada. En los CSV anteriores el objeto en x=0 era no letal, se ignora solo ese centro. La ventana de observación es limitada.

StrictSession valida intento, paso, acción y victoria; si hay una anomalía interrumpe la ejecución en vez de entrenar con datos corruptos. El porcentaje geométrico sigue dependiendo de level_length y se registra el porcentaje nativo en debug_native_percent. El parche no prueba que se hayan eliminado los reinicios internos del motor; los detecta. El test TCP antiguo de la rama que simula auto-restart ya no representa el nuevo protocolo; usar test_gd_update.py y actualizar aquel test antes de merge.

train_bc_real.py acepta ahora policy=planner, mantiene los filtros previos. train_rl.py falla si no existe --load. No se alteran las observaciones, la recompensa ni los pesos. Las pruebas Python son locales/simuladas; C++ no compilado aquí. Si falla geode build o la prueba B, conservar logs y no entrenar.
