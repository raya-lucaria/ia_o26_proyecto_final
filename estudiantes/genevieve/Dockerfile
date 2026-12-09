# Imagen de Genevieve (Día 12): la misma para la web, el worker y las migraciones.
#
# - Python 3.11 sobre Debian 13 (trixie), en su versión "slim" (sin lo que no se usa).
#   Debian 13 trae FFmpeg 7.1, la misma versión con la que se desarrolla y prueba
#   (con la 5.1 de Debian 12 fallaba la mezcla de música con el audio original).
# - FFmpeg de Debian: GPL y redistribuible (el que trae imageio-ffmpeg es "nonfree";
#   ver docs/GENEVIEVE_TERCEROS.md). imageio-ffmpeg lo usa vía IMAGEIO_FFMPEG_EXE.
# - Tipografías libres para el texto sobre la obra: DejaVu (latín) y Noto (resto).
# - La app corre con un usuario sin privilegios, nunca como root.
# - Esta imagen NO se publica en ningún registro: se construye en el servidor.
FROM python:3.11-slim-trixie

# Sin archivos .pyc ni salida retenida (los registros aparecen al momento).
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    IMAGEIO_FFMPEG_EXE=/usr/bin/ffmpeg

# Los paquetes de Debian se descargan por HTTPS (además de ir firmados).
RUN sed -i 's|http://deb.debian.org|https://deb.debian.org|g' /etc/apt/sources.list.d/debian.sources \
    && apt-get update \
    && apt-get install -y --no-install-recommends ffmpeg fonts-dejavu-core fonts-noto-core \
    && rm -rf /var/lib/apt/lists/*

# Usuario "genevieve" (uid 10001) dueño de sus datos.
RUN useradd --create-home --uid 10001 genevieve
WORKDIR /app

# Primero solo lo necesario para instalar dependencias (así Docker reutiliza esta capa
# si solo cambia el código).
COPY pyproject.toml README.md requirements.lock ./
COPY src ./src
# requirements.lock fija las versiones exactas (las probadas en la Mac).
# [voz]: Whisper local para los subtítulos (Paso 32).
RUN pip install -c requirements.lock -e ".[voz]"

# Modelo de Whisper "base" (cuantizado en int8 al cargarlo) DENTRO de la imagen: así el servidor
# nunca lo descarga mientras atiende a una artista, y funciona sin salir a internet.
ENV GENEVIEVE_WHISPER_DIR=/opt/whisper \
    GENEVIEVE_WHISPER_MODEL=base
RUN python -c "from faster_whisper.utils import download_model; download_model('base', cache_dir='/opt/whisper')" \
    && chmod -R a+rX /opt/whisper
# Desde aquí, nada de Hugging Face en tiempo de ejecución.
ENV HF_HUB_OFFLINE=1

# El resto: migraciones, datos sintéticos de las tendencias curadas, herramientas.
COPY alembic.ini ./
COPY migrations ./migrations
COPY migrations_cell ./migrations_cell
COPY data/synthetic ./data/synthetic
COPY tools ./tools

# La carpeta de datos privados es un volumen (no vive en la imagen).
RUN mkdir -p /app/data/private && chown -R genevieve:genevieve /app/data/private
USER genevieve

EXPOSE 8000
CMD ["python", "-m", "genevieve.web"]
