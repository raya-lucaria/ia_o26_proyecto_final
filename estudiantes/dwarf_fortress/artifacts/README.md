# External trained models

The course requires trained weights to be distributed separately from the source tree. Download Alondra's unchanged checkpoints from the [alondra-models-v1 GitHub Release](https://github.com/ariadnaquijano/ia_o26_proyecto_final/releases/tag/alondra-models-v1). The release includes `SHA256SUMS.txt` with original paths and intended use.

The final standalone Policy-Value agent and final Neural-guided MCTS agent both load the selected Policy-Value checkpoint at `policy_value/model.pt` under the configured artifact root. Its SHA-256 is `f5869834839fbf32a3794fa4f2d480b77ad61806391dc927848e7a36452c4fd5`. Docker downloads the release asset to `/artefactos/policy_value/model.pt` and verifies the hash before copying source.

The release also preserves the smoke checkpoint and the original and v2 Neural MCTS research checkpoints. The latter two are not selected for the frozen final comparison; `improved_v2.pt` is retained to reproduce the reported v2 development evaluation. None of these weights is retrained or modified.

For a local artifact root, place the release asset `alondra-policy-value-model.pt` at `<artifact-root>/policy_value/model.pt`; the standalone Policy-Value and Neural-guided MCTS loaders use that same path.

## Windows download

~~~powershell
$env:ARTEFACTOS = Join-Path $PWD 'artifacts'
New-Item -ItemType Directory -Force (Join-Path $env:ARTEFACTOS 'policy_value') | Out-Null
Invoke-WebRequest 'https://github.com/ariadnaquijano/ia_o26_proyecto_final/releases/download/alondra-models-v1/alondra-policy-value-model.pt' -OutFile (Join-Path $env:ARTEFACTOS 'policy_value/model.pt')
(Get-FileHash (Join-Path $env:ARTEFACTOS 'policy_value/model.pt') -Algorithm SHA256).Hash
~~~

The expected hash is `f5869834839fbf32a3794fa4f2d480b77ad61806391dc927848e7a36452c4fd5`. Keep this artifact root outside any source archive or Git commit.
