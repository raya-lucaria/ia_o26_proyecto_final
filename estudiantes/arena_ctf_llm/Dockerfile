# Imagen del verificador de aislamiento. Solo biblioteca estándar.
FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY verificador/ .
USER 1000:1000
CMD ["python", "verificar_aislamiento.py"]
