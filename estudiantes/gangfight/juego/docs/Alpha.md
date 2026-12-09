# Alpha

El selector muestra una sola política de nuestro benchmark, **Alpha** (`minizero-edge-policy`). Carga la candidata de borde elegida con validation: segunda corrida, época 16. Los CPU, genéticos, Jaguar y modelos de los compañeros conservan sus opciones. Los pesos y roles históricos de MiniZero siguen disponibles para evaluación, sin opciones adicionales en el selector.

El recurso `Policies/MiniZero/V3EdgeSafe` conserva 24 entradas, 16 unidades ocultas y 16 acciones. Usa su política directamente y el traductor `FinishingControl` para agarre, carga y suelta. Solo admite 1v1 en plataforma.

La selección usó exclusivamente validation. Puntos por ronda (victoria 1, empate 0.5): candidata 0.7292 frente a 0.6701 de v3; caídas sin crédito 0 frente a 1. El test posterior obtuvo 0.6667 frente a 0.6736, sin demostrar superioridad global; no se cambió el checkpoint al ver test. Las caídas sin crédito en test fueron cero para ambas. Es una adaptación experimental de búsqueda física y destilación, no AlphaZero/MCTS completo.

Se publican los pesos de borde anteriores, no los experimentos posteriores de ampliación de seguridad ni los cambios WebGL locales. SHA-256: `55fd5de6864b79b2bc8acda827faa2e3dc03f0f65335811338451f471a87094a`.

Para jugar: abrir la arena, pulsar Play, configurar dos participantes en plataforma y seleccionar **Alpha** como CPU.
