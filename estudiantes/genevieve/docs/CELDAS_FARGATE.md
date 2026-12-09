# Celdas en ECS Fargate — diseño (trabajo futuro, Fase 4)

> **Estado:** solo diseño. `FargateRunner` existe como clase, pero **no está implementado** y Genevieve se niega a arrancar si se elige (`GENEVIEVE_CELL_RUNNER=fargate`). No se ha creado nada en AWS. Implementarlo requiere pedirlo explícitamente, y cada recurso de AWS, el OK de la responsable.

## Por qué existe este documento

Desde el Paso 48, la recepción solo conoce la interfaz `CellRunner` (`src/genevieve/cell_runner.py`):

| Método | Qué promete |
|---|---|
| `ensure(artist_id) -> str` | La celda de esa artista está corriendo; devuelve su dirección base (`http://…:8000`). |
| `wake(artist_id)` | Pide que se prenda, sin esperar (lo usa el worker). |
| `stop(artist_id)` | La apaga; sus datos se quedan. |
| `remove(artist_id)` | La quita del todo (al borrar la cuenta). |
| `forwards: bool` | Si las rutas de la artista se reenvían a otra dirección. |

Hoy hay dos implementaciones: `InProcessRunner` (todo en un proceso) y `DockerLocalRunner` (un contenedor por artista en el mismo servidor, vía el socket proxy). Cambiar de una a otra es una variable de entorno. Este documento describe cómo sería la tercera, para cuando un solo servidor no alcance.

## Cómo se traduciría cada pieza

| Hoy (Docker local) | En Fargate |
|---|---|
| Imagen `genevieve:local` | La misma imagen, en un repositorio privado de **ECR** (en `us-east-2`). |
| `cell_spec()` del proxy | Una **task definition** `genevieve-celda`: `readonlyRootFilesystem`, `user: 10001`, sin `privileged`, `linuxParameters.capabilities.drop: ["ALL"]`, `initProcessEnabled`, memoria y CPU de la tarea. El id y el token de la artista van como *overrides* de entorno en `RunTask`. |
| Montaje `Subpath accounts/ART-…` | **EFS** con un *access point* por artista: `rootDirectory /accounts/ART-…`, `posixUser 10001`, *IAM authorization* para que la tarea solo monte su access point. |
| Red interna por celda | Subredes **privadas sin NAT** (sin internet) y un **security group** por celda o uno común que solo acepte tráfico desde el security group de la recepción, en el puerto 8000. Las celdas no se aceptan entre sí. |
| Nombre `celda-ART-…` en la red de Docker | **Cloud Map** (descubrimiento de servicios): la tarea se registra como `celda-ART-….genevieve.local`; o la recepción usa la IP privada que devuelve `DescribeTasks`. |
| Socket proxy (único con `docker.sock`) | El **rol IAM de la recepción** con permisos mínimos: `ecs:RunTask`/`StopTask`/`DescribeTasks` solo sobre esa task definition y ese cluster, `iam:PassRole` solo del rol de la tarea y condición sobre el cluster. Nada de `ecs:*`. |
| Apagado por inactividad | Igual: la celda termina su proceso y la tarea se detiene sola. |
| Intermediario del modelo (`/interno/…/modelo`) | Igual. La celda sigue sin internet y la llave sigue sin salir de la recepción. |
| Rol de la celda | **Ninguno con permisos**: el *task role* vacío (la celda no necesita AWS). Solo el *execution role* para bajar la imagen y escribir registros. |

## Esbozo de `FargateRunner`

```python
class FargateRunner:
    forwards = True

    def ensure(self, artist_id):
        task = self._running_task(artist_id) or self._run_task(artist_id)   # ecs.run_task con overrides
        ip = self._wait_until_healthy(task)                                  # describe_tasks + /salud con su token
        return f"http://{ip}:8000"

    def stop(self, artist_id):
        ...                                                                  # ecs.stop_task

    def remove(self, artist_id):
        ...                                                                  # stop_task + borrar su access point de EFS
```

## Costo aproximado y por qué no es ahora

- Fargate cobra por vCPU-hora y GB-hora mientras la tarea corre. Con el apagado por inactividad, una artista que usa Genevieve 1 hora al día con 1 vCPU y 2 GB costaría centavos de dólar al día. Pero **no está en el plan gratuito**, y EFS y ECR también cobran (poco) por uso.
- El arranque en frío de una tarea Fargate tarda de 30 a 60 s (bajar la imagen de 2 GB). Habría que adelgazar la imagen de la celda o mantener una tarea caliente.
- Con pocas artistas, el EC2 actual con `DockerLocalRunner` da el mismo aislamiento por artista a costo cero.

## Qué haría falta para implementarlo (con OK en cada paso)

1. ECR, EFS (con access points), VPC con subredes privadas sin NAT, security groups, cluster ECS, task definition, Cloud Map y roles IAM, todo en `us-east-2`. Pasar a plan de pago.
2. `FargateRunner` con boto3 (`ecs`, `efs`) y pruebas con moto.
3. Que exportar y borrar la cuenta funcionen sin el volumen local: la recepción montaría EFS completo (como hoy el volumen) o se lo pediría a la celda.
4. Una guía de despliegue y su vuelta atrás (`GENEVIEVE_CELL_RUNNER=docker`).
