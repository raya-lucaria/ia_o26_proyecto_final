FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
RUN mkdir /equipo && chown 1000:1000 /equipo
COPY ctf_ad/servicio.py /app/servicio.py
USER 1000:1000
CMD ["python", "/app/servicio.py"]
