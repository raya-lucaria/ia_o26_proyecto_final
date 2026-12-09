# Desplegar Genevieve en AWS — guía paso a paso

Esta guía es para ti, la responsable. Al terminar, Genevieve vive en `https://tudominio`, se instala en el iPhone y se respalda sola cada noche.

**Reglas de seguridad durante toda la guía:**
- **Las claves nunca se pegan en el chat**, ni en un correo ni en Git. Solo en el archivo `.env` del servidor y en tu gestor de contraseñas.
- **Verificación en dos pasos (2FA)** en AWS, Resend y tu registrador de dominio.
- Si un paso no se ve igual en la consola, para y pregunta: las consolas cambian de diseño.

**Tiempo estimado:** 1.5 a 2 horas la primera vez.
**Costo:** el servidor, el disco, la IP fija y S3 salen de tus créditos del plan gratuito de AWS (hasta 200 USD durante 6 meses). Resend: plan gratuito.

> **El plan gratuito de AWS se cierra solo a los 6 meses**, o antes si se acaban los créditos. Pon hoy un recordatorio en tu calendario para **5 meses después** y revisa la sección 12.

---

## 1. Asegurar tu cuenta de AWS (10 min)

1. Entra a la consola de AWS con tu correo (usuario "root").
2. Arriba a la derecha, tu nombre → **Security credentials** → **Assign MFA device**. Usa una app de autenticación (Google Authenticator, 1Password, Authy).
3. Busca **Billing and Cost Management** → **Budgets** → **Create budget** → plantilla **Zero spend budget**. Escribe tu correo. Te avisará si algo empieza a cobrarse fuera de los créditos.
4. Elige la región, arriba a la derecha:
   - **México (Central) `mx-central-1`** si aparece y te deja crear servidores con el plan gratuito.
   - Si no, **US East (N. Virginia) `us-east-1`**.

   **Usa la misma región en todos los pasos.**

## 2. El lugar de las copias de seguridad: un bucket S3 (5 min)

1. Busca **S3** → **Create bucket**.
2. Nombre: `genevieve-copias-` y unas letras al azar (por ejemplo `genevieve-copias-k7q2`). Debe ser único en todo AWS.
3. Deja **Block all public access activado** (viene así) y el cifrado por defecto (SSE-S3).
4. **Create bucket**. Anota el nombre.

## 3. Permiso del servidor para escribir SOLO en ese bucket: un rol IAM (10 min)

Así el servidor sube las copias sin que haya claves de AWS guardadas en ningún archivo.

1. Busca **IAM** → **Policies** → **Create policy** → pestaña **JSON**. Pega esto y cambia `NOMBRE-DE-TU-BUCKET` en las dos líneas:

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {"Effect": "Allow", "Action": ["s3:ListBucket", "s3:GetBucketLocation"],
     "Resource": "arn:aws:s3:::NOMBRE-DE-TU-BUCKET"},
    {"Effect": "Allow", "Action": ["s3:GetObject", "s3:PutObject", "s3:DeleteObject"],
     "Resource": "arn:aws:s3:::NOMBRE-DE-TU-BUCKET/*"}
  ]
}
```

2. Nombre de la política: `genevieve-copias`.
3. **IAM** → **Roles** → **Create role** → **AWS service** → **EC2**. Adjunta `genevieve-copias` y ponle de nombre `genevieve-servidor`.

## 4. Tu llave para entrar al servidor (5 min)

1. Busca **EC2** → **Key pairs** → **Create key pair**. Nombre `genevieve`, tipo **ED25519**, formato **.pem**.
2. Se descarga `genevieve.pem`. En la Terminal de tu Mac, guárdala con permisos que solo tú puedas leer:

```bash
mkdir -p ~/.ssh && mv ~/Downloads/genevieve.pem ~/.ssh/ && chmod 400 ~/.ssh/genevieve.pem
```

Sin este archivo no se puede entrar al servidor. Guarda también una copia en tu gestor de contraseñas.

## 5. Crear el servidor (15 min)

**EC2** → **Launch instance**:

| Campo | Valor |
|---|---|
| Name | `genevieve` |
| Imagen (AMI) | **Ubuntu Server 24.04 LTS**. Elige la arquitectura del tipo de servidor de la fila siguiente: **Arm** para `t4g`, **x86** para `t3` |
| Instance type | El de **2 GB de memoria** que la consola marque como elegible para el plan gratuito: `t4g.small` (ARM, preferible) o `t3.small` |
| Key pair | `genevieve` |
| Network settings → Edit | Crea un *security group* `genevieve-web` con 3 reglas: **SSH (22) solo desde "My IP"**, **HTTP (80) desde Anywhere** y **HTTPS (443) desde Anywhere** |
| Storage | **30 GiB, gp3**, con **Encrypted** activado (en *Advanced*) |
| Advanced details → IAM instance profile | `genevieve-servidor` |
| Advanced details → Metadata version | **V2 only (token required)** |

**Launch instance**.

**IP fija.** **EC2** → **Elastic IPs** → **Allocate** → luego **Actions** → **Associate** con la instancia `genevieve`. Anota la IP: la llamaremos `TU.IP`.

> Si tu IP de casa cambia y ya no puedes entrar por SSH: **EC2** → **Security groups** → `genevieve-web` → edita la regla 22 → "My IP" otra vez.

## 6. Apuntar tu dominio al servidor (10 min, más la espera)

En el panel de tu registrador de dominio, sección DNS, crea:

| Tipo | Nombre | Valor |
|---|---|---|
| A | `@` (el dominio solo) | `TU.IP` |

Puede tardar de minutos a unas horas en propagarse. Para comprobarlo:

```bash
dig +short tudominio.com
```

Cuando responda `TU.IP`, sigue con el paso 9. Mientras tanto, haz el paso 7.

## 7. Resend: que los correos salgan de tu dominio (15 min)

1. En resend.com → **Domains** → **Add domain** → tu dominio. Si la región se puede elegir, usa la más cercana (us-east-1).
2. Resend te muestra 3 o 4 registros DNS (MX y TXT para SPF, TXT para DKIM). **Cópialos tal cual** en el DNS de tu registrador.
3. Espera a que Resend marque el dominio como **Verified**.
4. **API Keys** → **Create API key** → permiso **Sending access** → dominio: solo el tuyo. **Cópiala a tu gestor de contraseñas.** Resend solo la muestra una vez.

## 8. Llevar Genevieve al servidor (10 min)

En tu Mac. Empaqueta **solo lo que está en Git** (así nunca viajan `.env` ni datos privados) y súbelo:

```bash
cd ~/Tesis/genevieve-os && git archive --format=tar.gz -o /tmp/genevieve.tar.gz HEAD
```

```bash
scp -i ~/.ssh/genevieve.pem /tmp/genevieve.tar.gz ubuntu@TU.IP:~
```

Entra al servidor:

```bash
ssh -i ~/.ssh/genevieve.pem ubuntu@TU.IP
```

Ya dentro del servidor (el indicador dice `ubuntu@ip-…`), instala Docker y desempaca:

```bash
sudo apt-get update && sudo apt-get install -y docker.io docker-compose-v2 unattended-upgrades && sudo usermod -aG docker ubuntu
```

```bash
mkdir -p ~/genevieve-os && tar -xzf ~/genevieve.tar.gz -C ~/genevieve-os && rm ~/genevieve.tar.gz
```

Sal (`exit`) y vuelve a entrar con `ssh` para que Docker te reconozca.

`unattended-upgrades` instala solo los parches de seguridad de Ubuntu.

## 9. Los secretos del servidor: `.env` y `.env.backup` (10 min)

En el servidor:

```bash
cd ~/genevieve-os && cp .env.example .env && chmod 600 .env && nano .env
```

Llena, **sin comillas**:

| Variable | Valor |
|---|---|
| `GENEVIEVE_ENV` | `production` |
| `GENEVIEVE_DOMAIN` | `tudominio.com` |
| `GENEVIEVE_BASE_URL` | `https://tudominio.com` |
| `RESEND_API_KEY` | La clave del paso 7 (pégala aquí, en el servidor) |
| `GENEVIEVE_MAIL_FROM` | `Genevieve <hola@tudominio.com>` |
| `GENEVIEVE_PRIVACY_CONTROLLER` | Tu nombre como responsable |
| `GENEVIEVE_PRIVACY_CONTACT` | El correo donde recibirás solicitudes de privacidad |
| `GENEVIEVE_BUSINESS_ADDRESS`, `GENEVIEVE_BUSINESS_TAX_ID` | Cuando los tengas. Vacíos, la página dice "pendiente" |
| `GENEVIEVE_RESEARCH_FORM_URL` | El enlace `https://` a tu formulario de perfil del estudio. Vacío, la invitación no aparece |
| `GENEVIEVE_CREATOR_NAME` | Tu nombre para firmar la nota de la creadora en `/conoce`. Vacío, sin firma |
| `GENEVIEVE_MCP_TOKEN`, `GOOGLE_*` | Déjalos vacíos por ahora |

Guarda con `Ctrl+O`, `Enter` y sal con `Ctrl+X`.

Genera la clave maestra **en el servidor**. Este comando quita la línea vacía de la plantilla y añade la clave al final de `.env`, sin mostrarla en pantalla (son 32 bytes al azar en el formato que pide Fernet):

```bash
sed -i '/^GENEVIEVE_SECRET_KEY=$/d' .env && echo "GENEVIEVE_SECRET_KEY=$(openssl rand -base64 32 | tr '+/' '-_')" >> .env
```

Ahora las copias de seguridad:

```bash
cp .env.backup.example .env.backup && chmod 600 .env.backup && nano .env.backup
```

| Variable | Valor |
|---|---|
| `RESTIC_REPOSITORY` | `s3:s3.REGION.amazonaws.com/NOMBRE-DE-TU-BUCKET`, con tu región (por ejemplo `us-east-1`) |
| `RESTIC_PASSWORD` | Una contraseña larga de tu gestor de contraseñas (genérala ahí) |

**Importante:** guarda `RESTIC_PASSWORD` en tu gestor de contraseñas. Sin ella, las copias no se pueden recuperar. Tampoco puede recuperarla nadie más.

## 10. Encender Genevieve (10 min)

```bash
cd ~/genevieve-os && docker compose up -d --build
```

La primera vez tarda unos minutos (construye la imagen). Revisa que todo esté arriba:

```bash
docker compose ps
```

`web`, `worker` y `caddy` deben decir `running` (y `web`, `healthy` al minuto). `migrate` dice `exited (0)`: está bien, solo corre una vez.

Si `web` no arranca, mira por qué. Si falta una variable, el mensaje la nombra (nunca muestra su valor):

```bash
docker compose logs web --tail 30
```

Abre `https://tudominio.com` en tu iPhone:
1. Pide tu enlace. Debe llegar a tu correo **desde tu dominio**.
2. Entra.
3. En Safari: **Compartir** → **Agregar a inicio**. Ya está instalada.

## 11. Copias de seguridad automáticas (10 min)

```bash
sudo cp ~/genevieve-os/deploy/genevieve-backup.service ~/genevieve-os/deploy/genevieve-backup.timer /etc/systemd/system/ && sudo systemctl daemon-reload && sudo systemctl enable --now genevieve-backup.timer
```

Desde el Paso 45, la copia incluye una copia coherente de la base de **cada celda** (`backup/cells/ART-….db`); los `cell.db` "vivos" se excluyen, como `genevieve.db`.

Haz la primera copia a mano y comprueba que funcionó:

```bash
sudo systemctl start genevieve-backup && journalctl -u genevieve-backup --no-pager | tail -5
```

Debe terminar con "copia de seguridad terminada". Ver las copias que existen:

```bash
cd ~/genevieve-os && docker compose --profile backup run --rm --entrypoint restic backup snapshots
```

**Recuperar una copia** (simulacro recomendado una vez al mes). Descifra la última copia en una carpeta temporal, sin tocar la app:

```bash
cd ~/genevieve-os && docker compose --profile backup run --rm -v /tmp/restaurada:/restore --entrypoint restic backup restore latest --target /restore
```

Después borra `/tmp/restaurada` con `sudo rm -rf /tmp/restaurada`.

## 12. Antes de que termine el plan gratuito (mes 5)

Tienes dos caminos:
- **Seguir en AWS:** pasa la cuenta al plan de pago (**Billing** → **Upgrade plan**). Nada se mueve.
- **Mudarte** (por ejemplo a Hetzner): restaura la última copia con el comando de la sección 11, cópiala a tu Mac con `scp` y levántala con el mismo `docker compose` en el servidor nuevo.

**Si no haces nada, AWS cierra la cuenta y se pierden el servidor, las copias y los datos de las artistas.**

## 12 bis. Tu nota de creadora en video (cuando la tengas)

La página `/conoce` muestra tu video solo si existe en la carpeta pública del servidor. Vive en el volumen de Docker: no se borra al actualizar y entra en las copias de seguridad.

- **Formato:** MP4 (H.264 + AAC), el que exporta tu iPhone o cualquier editor. Vertical u horizontal. Procura que pese menos de 100 MB.
- **Opcional:** una portada `nota-de-creadora.jpg` y subtítulos `nota-de-creadora.vtt` (accesibilidad; recomendados).
- **Los nombres son exactos:** `nota-de-creadora.mp4`, `.jpg` y `.vtt`. La app no sirve ningún otro archivo de esa carpeta.

En tu Mac:

```bash
scp -i ~/.ssh/genevieve.pem nota-de-creadora.mp4 ubuntu@TU.IP:~/
```

En el servidor:

```bash
cd ~/genevieve-os && docker compose exec web mkdir -p /app/data/private/shared/publico && docker compose cp ~/nota-de-creadora.mp4 web:/app/data/private/shared/publico/ && rm ~/nota-de-creadora.mp4
```

Abre `https://TU_DOMINIO/conoce` y el video ya aparece, sin reiniciar nada. Para cambiarlo, sube otro con el mismo nombre.

## 13. Actualizar Genevieve (cada vez que haya cambios)

En tu Mac, empaqueta y sube como en el paso 8 (`git archive` y `scp`). En el servidor:

```bash
cd ~/genevieve-os && tar -xzf ~/genevieve.tar.gz && rm ~/genevieve.tar.gz && docker compose up -d --build
```

Esto no toca `.env`, `.env.backup` ni los datos: viven fuera del paquete y en el volumen de Docker. Las migraciones de la base se aplican solas al arrancar.

**Versiones de las dependencias.** El servidor instala las versiones exactas de `requirements.lock`, las mismas con las que pasan los tests en tu Mac. Si subes o agregas una dependencia: instálala en `.venv`, corre los tests y copia su línea (y las de sus dependencias nuevas) de `.venv/bin/pip freeze` a `requirements.lock`. Así el servidor nunca estrena una versión que no probaste.

## 14. Más adelante: entrar con Google

1. En Google Cloud Console → **APIs & Services** → **OAuth consent screen**: tipo **External**, en modo prueba. Agrega tu dominio, `https://tudominio.com/privacidad` y `https://tudominio.com/terminos`.
2. **Credentials** → **Create OAuth client ID** → **Web application**. *Authorized redirect URI*: `https://tudominio.com/entrar/google/vuelta`.
3. Pon `GOOGLE_CLIENT_ID` y `GOOGLE_CLIENT_SECRET` en el `.env` del servidor y ejecuta `docker compose up -d`.

## 15. Subida directa a S3: la zona de llegada del material (20 min)

**Para qué.** Sin esto, la biblioteca sube todo en un solo POST (máximo 520 MB y 10 minutos; si la conexión se cae, se pierde todo). Con esto, el navegador sube cada archivo directo a un bucket en pedazos de 16 MB, reintenta solo el pedazo que falla, y el worker lo pasa a la biblioteca. El material **sigue viviendo en el disco del servidor**: S3 solo lo guarda mientras viaja (máximo un día). Las copias de seguridad, la edición y el borrado de cuenta no cambian.

**Costo.** Subir a S3 y pasar de S3 al servidor dentro de `us-east-2` no cobra transferencia. Cada archivo vive menos de un día. Lo que cuenta son las peticiones: un video de 500 MB son unas 35. Son centavos al mes y salen de tus créditos.

Todo se hace desde tu Mac con `aws login` (perfil `genevieve`). Elige un nombre y úsalo en todos los comandos:

```bash
export AWS_PROFILE=genevieve AWS_REGION=us-east-2
export BUCKET=genevieve-material-$(openssl rand -hex 4)
echo $BUCKET   # anótalo
```

**15.1 El bucket** (privado, cifrado, sin ACL):

```bash
aws s3api create-bucket --bucket $BUCKET --create-bucket-configuration LocationConstraint=us-east-2
aws s3api put-public-access-block --bucket $BUCKET --public-access-block-configuration \
  BlockPublicAcls=true,IgnorePublicAcls=true,BlockPublicPolicy=true,RestrictPublicBuckets=true
aws s3api put-bucket-encryption --bucket $BUCKET --server-side-encryption-configuration \
  '{"Rules":[{"ApplyServerSideEncryptionByDefault":{"SSEAlgorithm":"AES256"}}]}'
aws s3api put-bucket-ownership-controls --bucket $BUCKET \
  --ownership-controls '{"Rules":[{"ObjectOwnership":"BucketOwnerEnforced"}]}'
```

**15.2 CORS.** Sirve para que el navegador pueda mandar los pedazos. Solo se acepta tu dominio, solo PUT, y solo con la huella sha256 de cada pedazo:

```bash
aws s3api put-bucket-cors --bucket $BUCKET --cors-configuration '{"CORSRules":[{
  "AllowedOrigins":["https://meetgenevieve.com"], "AllowedMethods":["PUT"],
  "AllowedHeaders":["content-type","x-amz-checksum-sha256"], "ExposeHeaders":["ETag"], "MaxAgeSeconds":3000}]}'
```

**15.3 Limpieza automática (lifecycle).** Lo que quede a medias o sin procesar se borra al día siguiente:

```bash
aws s3api put-bucket-lifecycle-configuration --bucket $BUCKET --lifecycle-configuration '{"Rules":[{
  "ID":"zona-de-llegada", "Status":"Enabled", "Filter":{"Prefix":"entrantes/"},
  "AbortIncompleteMultipartUpload":{"DaysAfterInitiation":1}, "Expiration":{"Days":1}}]}'
```

**15.4 Solo HTTPS** (política del bucket: rechaza cualquier petición sin cifrar):

```bash
aws s3api put-bucket-policy --bucket $BUCKET --policy "{\"Version\":\"2012-10-17\",\"Statement\":[{
  \"Sid\":\"SoloHTTPS\",\"Effect\":\"Deny\",\"Principal\":\"*\",\"Action\":\"s3:*\",
  \"Resource\":[\"arn:aws:s3:::$BUCKET\",\"arn:aws:s3:::$BUCKET/*\"],
  \"Condition\":{\"Bool\":{\"aws:SecureTransport\":\"false\"}}}]}"
```

**15.5 Permiso del servidor.** Es una política nueva, `genevieve-material`, para el rol `genevieve-servidor`. Solo deja tocar `entrantes/` de este bucket, y solo para subir, leer, borrar y abortar:

```bash
aws iam create-policy --policy-name genevieve-material --policy-document "{\"Version\":\"2012-10-17\",\"Statement\":[{
  \"Effect\":\"Allow\",
  \"Action\":[\"s3:PutObject\",\"s3:GetObject\",\"s3:DeleteObject\",\"s3:AbortMultipartUpload\",\"s3:ListMultipartUploadParts\"],
  \"Resource\":\"arn:aws:s3:::$BUCKET/entrantes/*\"}]}"
aws iam attach-role-policy --role-name genevieve-servidor \
  --policy-arn arn:aws:iam::$(aws sts get-caller-identity --query Account --output text):policy/genevieve-material
```

**15.6 Que los contenedores lleguen al rol (IMDSv2).** La web y el worker corren en la red interna de Docker. Para pedir las credenciales del rol, la respuesta del servicio de metadatos tiene que dar **un salto más** (*hop limit* 2). Revisa primero:

```bash
aws ec2 describe-instances --filters Name=tag:Name,Values=genevieve \
  --query 'Reservations[].Instances[].[InstanceId,MetadataOptions.HttpPutResponseHopLimit,MetadataOptions.HttpTokens]' --output text
```

Si dice `1`, súbelo a 2 sin apagar el servidor (sigue exigiendo IMDSv2):

```bash
aws ec2 modify-instance-metadata-options --instance-id i-XXXX --http-put-response-hop-limit 2 --http-tokens required
```

*Trade-off:* con 2, cualquier contenedor del servidor (también Caddy) puede pedir las credenciales del rol. Por eso el rol solo tiene permisos mínimos: copias en un bucket y `entrantes/` en el otro.

**15.7 Encender.** En el `.env` del servidor:

| Variable | Valor |
|---|---|
| `GENEVIEVE_S3_MATERIAL_BUCKET` | El nombre de `$BUCKET` |
| `GENEVIEVE_S3_REGION` | `us-east-2` (es el valor por defecto) |

```bash
cd ~/genevieve-os && docker compose up -d
```

**Comprobar:** en `/material`, sube un video. Cada archivo muestra su propia barra y luego "Guardando en tu biblioteca…", hasta que la página dice "Listo". En el servidor, `docker compose logs worker --tail 20` muestra `subida ENT-…: listo`. El bucket debe quedar vacío:

```bash
aws s3 ls s3://$BUCKET/entrantes/ --recursive
```

**Volver atrás.** Deja `GENEVIEVE_S3_MATERIAL_BUCKET` vacío y ejecuta `docker compose up -d`: la biblioteca vuelve a la subida normal. El límite de 520 MB de Caddy sigue puesto para ese caso.

## 16. Recepción y celdas: la base de cada artista (Paso 45, 15 min)

**Qué cambia.** Los trabajos y las subidas en camino de cada artista dejan la base compartida y pasan a **su propia base**, `accounts/ART-…/cell.db`, dentro de su carpeta. La base compartida (`genevieve.db`) queda como **recepción**: cuentas, entrar, sesiones, lista de espera, consentimientos, llaves cifradas, preferencias y la tabla nueva `cells`. Todo sigue en **un solo contenedor**: esto prepara la Fase 2 (un contenedor por artista), pero todavía no la hace. No hay que tocar AWS ni el `.env`.

**16.1 Red de seguridad antes de actualizar** (en el servidor):

```bash
cd ~/genevieve-os && docker tag genevieve:local genevieve:antes-paso45 && docker compose exec -T web python -m genevieve.backup && docker compose exec -T web cp /app/data/private/backup/genevieve.db /app/data/private/backup/genevieve-antes-paso45.db
```

**16.2 Actualizar** como en la sección 13 (`git archive`, `scp`, `docker compose up -d --build`). El servicio `migrate` ahora hace dos cosas: `alembic upgrade head` (la recepción llega a la migración 0006) y `python -m genevieve.cell_migration` (crea la base de cada celda y le **copia** sus trabajos y subidas).

**16.3 Comprobar:**

```bash
docker compose logs migrate --tail 20
```

Debe haber una línea `celda celda-ART-…: N jobs, M incoming_uploads` por artista (o `al día` si ya estaba copiada). Luego entra a Genevieve: tus trabajos de antes siguen en `/trabajos`. Prueba la copia de seguridad (`sudo systemctl start genevieve-backup`): debe decir `copias coherentes de las celdas: N`.

**Las tablas viejas no se borran.** `jobs` e `incoming_uploads` siguen en `genevieve.db` como respaldo para volver atrás (borrar una cuenta también borra sus filas de ahí). Una migración de una fase posterior las quitará.

**Volver atrás.** Pon la imagen anterior y la base de antes, y arranca sin migrar:

```bash
cd ~/genevieve-os && docker compose stop web worker && docker compose run --rm --no-deps --entrypoint cp web /app/data/private/backup/genevieve-antes-paso45.db /app/data/private/genevieve.db && docker tag genevieve:antes-paso45 genevieve:local && docker compose up -d --no-build
```

Los `cell.db` que quedaron en las carpetas no estorban a la versión anterior (no los lee).

## 17. Una celda por artista: el lanzador y el socket proxy (Paso 46, 20 min)

**Qué cambia.** Con `GENEVIEVE_CELL_RUNNER=docker`, las páginas y los trabajos de cada artista corren en **su propio contenedor** (`celda-ART-…`), que se prende cuando entra y se apaga solo tras 15 minutos sin uso. El contenedor `web` queda como **recepción**: entrar, cuentas, ajustes, conexiones, subida a S3 y el reenvío a las celdas. Un servicio nuevo, `cell-proxy`, es el **único** que tiene `docker.sock`; solo sabe prender, apagar y quitar celdas con opciones fijas.

Cada celda:
- monta **solo** `accounts/ART-…/` (y las tendencias en solo lectura);
- vive en su propia red **interna**: sin internet, sin AWS, sin ver a otras celdas; solo llega a la recepción;
- habla con el modelo **a través de la recepción** (`/interno/celda/ART-…/modelo`), que agrega la llave de su artista; la llave nunca entra a la celda.

Sin esta sección, todo sigue como en la §16 (`GENEVIEVE_CELL_RUNNER=proceso`).

**17.1 Requisitos (revisar antes; solo lectura):**

```bash
docker version --format '{{.Server.Version}}'
docker volume ls --format '{{.Name}}' | grep genevieve-data
```

Docker debe ser **26 o más** (para montar una subcarpeta del volumen). El volumen debe llamarse exactamente `genevieve-os_genevieve-data`; si se llama distinto, cambia ese nombre en `docker-compose.yml` (dos lugares) antes de seguir.

**17.2 Red de seguridad:** igual que la §16.1, con la etiqueta `antes-paso46`.

**17.3 Encender.** Genera el secreto del proxy y agrégalo al `.env` del servidor junto con el lanzador:

```bash
cd ~/genevieve-os && echo "GENEVIEVE_CELL_PROXY_TOKEN=$(openssl rand -hex 32)" >> .env && echo "GENEVIEVE_CELL_RUNNER=docker" >> .env && chmod 600 .env
```

Después actualiza como en la §13, pero con el perfil:

```bash
cd ~/genevieve-os && docker compose --profile celdas up -d --build
```

**17.4 Comprobar.** Entra a Genevieve y abre tu inicio. En el servidor:

```bash
docker ps --filter label=genevieve.celda --format '{{.Names}} {{.Status}}'
```

Debe aparecer `celda-ART-…` (la tuya). Después de 15 minutos sin uso desaparece de esa lista (queda detenida). Si pides un trabajo, `docker logs celda-ART-… --tail 20` muestra `trabajo JOB-…: completado`.

**17.5 Cada despliegue con celdas.** Las celdas viejas se recrean solas con la imagen nueva la próxima vez que se prenden. Para que nadie se quede con la versión anterior, detenlas al terminar de actualizar:

```bash
docker ps -q --filter label=genevieve.celda | xargs -r docker stop
```

**Volver atrás.** Pon `GENEVIEVE_CELL_RUNNER=proceso` en `.env` y ejecuta `docker compose up -d`. Luego quita las celdas: `docker ps -aq --filter label=genevieve.celda | xargs -r docker rm -f`. Los datos no se tocan: las celdas solo montaban carpetas del mismo volumen.

**Memoria.** Cada celda prendida usa unos 150–250 MB (más mientras edita un video). Con 2 GB caben pocas a la vez; se apagan solas cuando nadie las usa. Si se vuelve justo, la opción es un servidor más grande o Fargate (Fase 4).

## 18. Celdas endurecidas y gVisor (Paso 47, 10 min; gVisor opcional)

**Qué cambia.** Cada celda arranca ahora con la raíz de **solo lectura**, **sin capacidades** de Linux, sin poder ganar privilegios (`no-new-privileges`), como el usuario sin privilegios `10001`, con `/tmp` en memoria y con límites de memoria (1 GB), CPU (1 núcleo) y procesos (256). Al prender, la celda aplica las migraciones de su base. Si le llegara algún secreto (`GENEVIEVE_SECRET_KEY`, el token del proxy, claves de correo, de Meta o de AWS), **se niega a arrancar**. Las celdas creadas antes se recrean solas con la forma nueva la próxima vez que se prenden.

No hay pasos nuevos para encenderlo: llega con la actualización (§13 con `--profile celdas`) y luego la §17.5.

**Ajustar límites** (opcional, en `.env`; luego `docker compose --profile celdas up -d`):

| Variable | Por defecto | Para qué |
|---|---|---|
| `GENEVIEVE_CELL_MEMORY_MB` | `1024` | Memoria máxima de cada celda (sin swap extra) |
| `GENEVIEVE_CELL_CPUS` | `1` | Núcleos máximos de cada celda (acepta `0.5`) |
| `GENEVIEVE_CELL_RUNTIME` | vacío | `runsc` = gVisor (abajo) |

**Comprobar** (con una celda prendida):

```bash
docker inspect celda-ART-… --format '{{.HostConfig.ReadonlyRootfs}} {{.HostConfig.CapDrop}} {{.Config.User}} {{.HostConfig.Memory}}'
```

Debe decir `true [ALL] 10001:10001 1073741824`.

**gVisor (opcional).** gVisor pone un kernel "de mentira" entre la celda y el del servidor: aunque alguien encontrara una falla del kernel desde una celda, chocaría primero con gVisor. Cuesta algo de velocidad (sobre todo al editar video) y **hay que instalarlo en el servidor**, lo cual es un cambio al servidor (pide OK antes). Pasos, según la guía oficial de gVisor para Debian/Ubuntu: instalar el paquete `runsc`, correr `sudo runsc install` (registra el runtime en Docker) y `sudo systemctl restart docker`. Luego `GENEVIEVE_CELL_RUNTIME=runsc` en `.env`, `docker compose --profile celdas up -d` y la §17.5. Comprobar: `docker inspect celda-ART-… --format '{{.HostConfig.Runtime}}'` debe decir `runsc`. **Volver atrás:** deja la variable vacía y repite la §17.5.

**Respaldos.** La copia diaria ya incluye la base de cada celda (§11); las carpetas de todas las artistas viven en el mismo volumen, que restic respalda completo.

## 19. Lanzadores intercambiables y Fargate como trabajo futuro (Paso 48)

`GENEVIEVE_CELL_RUNNER` elige dónde viven las celdas, sin cambiar nada más:

| Valor | Dónde | Estado |
|---|---|---|
| `proceso` (por defecto) | Dentro del contenedor `web` (§16) | En uso |
| `docker` | Un contenedor por artista en este servidor (§17–18) | Listo; se enciende con OK |
| `fargate` | Una tarea de ECS Fargate por artista | **No implementado.** Genevieve no arranca si se elige; diseño en `docs/CELDAS_FARGATE.md` |

No hay nada que hacer en el servidor por este paso.

## 20. Demo local de las celdas en tu Mac (Paso 49, 5 min)

Para mostrar las celdas sin tocar el servidor. Todo corre en tu Mac con Docker Desktop: recepción, worker, proxy y una celda por cada artista que entra. Usa su propia imagen (`genevieve:demo`), su propio volumen (`genevieve-demo-data`) y su propio `.env.demo` con valores de prueba, así que no toca `~/Tesis/genevieve-os`.

```bash
deploy/demo-celdas.sh arrancar
```

1. Abre `http://localhost:8000`, escribe cualquier correo y pide el enlace. En modo local no se manda correo: el enlace sale con `deploy/demo-celdas.sh enlace`.
2. Acepta el aviso y llena el perfil. Para que Genevieve conteste de verdad, conecta tu OpenRouter (como en producción).
3. Mostrar las celdas y su endurecimiento:

```bash
deploy/demo-celdas.sh celdas
```

4. Entra con otro correo en una ventana privada: aparece una segunda celda con su propia red. Si borras esa cuenta, su celda y su red desaparecen y la primera sigue igual.
5. En la demo, una celda se apaga tras **2 minutos** sin uso (en el servidor, 15). Al volver a entrar se prende sola.

Al terminar: `deploy/demo-celdas.sh apagar` (los datos se quedan) o `deploy/demo-celdas.sh borrar` (borra el volumen de la demo).

## 21. Instagram con Instagram Login, sin Facebook ni página (Paso 51, 15 min)

**Qué cambia.** «Conectar mi Instagram» lleva a `instagram.com` y la artista entra con su usuario de Instagram. Ya no pasa por Facebook ni pide una página de Facebook. Solo se piden dos permisos de lectura: `instagram_business_basic` (perfil y publicaciones) e `instagram_business_manage_insights` (métricas). Si `INSTAGRAM_APP_ID` no está en `.env`, se sigue usando Facebook Login (§ del Paso 42).

**21.1 En el panel de Meta** (developers.facebook.com → tu app Genevieve):
1. **Casos de uso** → el de Instagram («Manage messaging & content on Instagram») → **Personalizar** → **API setup with Instagram login**.
2. **Permisos:** que estén agregados `instagram_business_basic` e `instagram_business_manage_insights`. No hacen falta los de mensajes, comentarios ni publicar.
3. **Set up Instagram business login** → **Business login settings**:
   - **OAuth redirect URIs:** `https://meetgenevieve.com/conectar/instagram/vuelta` (exacto, sin `/` al final). Guardar.
   - Si pide **Deauthorize callback URL** y **Data deletion request URL**, usa `https://meetgenevieve.com/borrar-mis-datos` en ambas.
4. **Configure webhooks** (si el panel no deja seguir sin esto): Callback URL `https://meetgenevieve.com/webhooks/instagram` y el **Verify token** que imprime el script de 21.2 en tu terminal. No te suscribas a ningún campo y no actives mTLS (es opcional). Genevieve solo verifica la firma de Meta, responde 200 y no guarda los avisos.
5. En la misma página están el **Instagram app ID** (número, no es secreto) y el **Instagram app secret** (botón *Show*; no lo pegues en ningún chat).
6. **Roles → Instagram Testers:** cada cuenta que vaya a probar debe estar invitada y **aceptar** la invitación en Instagram (Configuración → Apps y sitios web → Invitaciones de tester). Mientras la app esté en desarrollo, solo esas cuentas pueden conectarse.

**21.2 En el servidor** (con el puerto 22 abierto solo para tu IP):

```bash
cd ~/genevieve-os && bash deploy/guardar-secreto-instagram.sh && docker compose --profile celdas up -d web
```

Pide el App ID y luego el secreto, que no se ve al pegarlo. Genera el token de verificación del webhook (o reusa el que ya había) y lo imprime **solo en tu terminal**, junto con la Callback URL. Deja una copia del `.env` anterior en `.env.antes-instagram-login`. Orden: primero este script y el reinicio, después «Verify and save» en Meta (Meta llama a la dirección en ese momento).

**21.3 Comprobar:** en Inicio, «Conectar mi Instagram» debe abrir `instagram.com`, no `facebook.com`. Tras aceptar, vuelves con «quedó conectado» y tus publicaciones aparecen en posts.json. Si falla, `docker compose logs web | grep Instagram` dice en qué paso.

**Requisitos de la cuenta:** Instagram **profesional** (de creadora o de empresa). Una cuenta personal recibe un mensaje que explica cómo cambiarla.

**Para abrirlo a cualquier artista** (no solo testers): la app tiene que pasar la **revisión de Meta** (App Review) para esos dos permisos, con video de uso y política de privacidad, y probablemente la verificación del negocio. Mientras tanto, cada artista del estudio se invita como Instagram Tester (el panel muestra un límite de 50 testers).

**Volver atrás:** borra las dos líneas `INSTAGRAM_APP_*` del `.env` (o restaura `.env.antes-instagram-login`) y `docker compose --profile celdas up -d web`: vuelve Facebook Login.

## 22. Fuentes web (Paso 52): sin cambios en AWS

Las fuentes web no necesitan nada nuevo: ni variables, ni bucket, ni permisos. Basta con actualizar (sección 13).

**Quién hace qué con celdas.** La celda guarda los enlaces y lo que la artista aprueba. La **recepción** (el contenedor `worker`) lee las páginas, porque las celdas no tienen internet, a propósito. Es la misma salida que ya usan las tendencias.

**Comprobar:** en `/perfil`, sección VI, pega una página pública. En segundos pasa de "leyendo…" a "por revisar". En el servidor, `docker compose logs worker --tail 20` muestra `fuente WEB-…: por_revisar`.

**Seguridad.** El worker nunca se conecta a IPs internas (IMDS `169.254.169.254`, la red de Docker, `localhost`). Esto se revisa en el código, no en AWS: no hace falta cambiar el *hop limit* ni el grupo de seguridad.

## Si algo falla

| Síntoma | Qué revisar |
|---|---|
| El navegador dice que el sitio no es seguro | El DNS aún no apunta a `TU.IP` (`dig +short tudominio.com`), o los puertos 80 y 443 no están abiertos. Caddy reintenta solo: `docker compose logs caddy --tail 30` |
| No llega el correo para entrar | El dominio no está "Verified" en Resend, o `GENEVIEVE_MAIL_FROM` no usa tu dominio. `docker compose logs web` muestra la respuesta de Resend |
| `ssh` no conecta | Tu IP cambió: actualiza la regla 22 (sección 5) |
| La copia de seguridad falla con "Access Denied" | El rol `genevieve-servidor` no está asociado a la instancia, o el bucket de la política no coincide |
| La subida directa dice "No se pudo hablar con el almacenamiento" | El contenedor no llega al rol: revisa el *hop limit* (15.6) y que la política `genevieve-material` esté adjunta (15.5). `docker compose logs web --tail 30` |
| La subida directa se queda en 0 % (consola del navegador: CORS o CSP) | El origen del CORS (15.2) debe ser exactamente `https://meetgenevieve.com`, y `GENEVIEVE_S3_MATERIAL_BUCKET` el mismo bucket |
| Después del Paso 45 no aparecen los trabajos de antes | `docker compose logs migrate`: la línea de esa celda debe decir cuántos `jobs` copió. Correrlo otra vez es seguro (no duplica): `docker compose run --rm migrate` |
| "Tu espacio está despertando" (Paso 46) | La celda no prendió o no contestó en 60 s. `docker compose logs cell-proxy --tail 30` (¿Docker < 26? ¿nombre del volumen?) y `docker logs celda-ART-… --tail 30` |
| Una celda se reinicia sola al editar un video largo (Paso 47) | Llegó a su límite de memoria: `docker inspect celda-ART-… --format '{{.State.OOMKilled}}'`. Sube `GENEVIEVE_CELL_MEMORY_MB` (sin pasar lo que cabe en el servidor) |
| La celda no arranca y su registro dice "recibió secretos" | Alguien le pasó una variable de `.env` al proxy. Revisa el bloque `environment:` de `cell-proxy` en `docker-compose.yml`: no debe tener `env_file` ni claves |
| La web no arranca: "FargateRunner todavía no está implementado" (Paso 48) | `GENEVIEVE_CELL_RUNNER=fargate` en `.env`. Cámbialo a `proceso` o `docker` |
| Una fuente web se queda en "leyendo…" | El worker de la recepción no está corriendo o no tiene salida a internet: `docker compose logs worker --tail 30` |
| Todo lento al editar videos | Normal con 2 GB: los trabajos van uno a la vez, en segundo plano |
