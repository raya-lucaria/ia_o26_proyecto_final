"""Envío de correos: el buzón de prueba (Día 7) y Resend (Día 12).

- OutboxMailer: ningún correo sale a internet. Guarda los mensajes en
  memoria (pruebas) y, si se pide, los muestra en la terminal (local).
- ResendMailer: el proveedor real en el servidor. Usa la API HTTP de
  Resend con la clave de la cuenta de la autora, que solo vive en el
  .env del servidor (RESEND_API_KEY). La clave nunca aparece en errores
  ni en registros.

Las dos clases tienen el mismo método send(): la aplicación no sabe cuál usa.
"""

# Permite escribir anotaciones como `str | None` sin evaluarlas al cargar.
from __future__ import annotations

# dataclass: el mensaje y el buzón. field: lista vacía por defecto.
from dataclasses import dataclass, field

# Protocol: interfaz sin herencia.
from typing import Protocol

# httpx: cliente HTTP (ya es dependencia del proyecto).
import httpx

# Dirección de la API de Resend para enviar un correo.
RESEND_URL = "https://api.resend.com/emails"


class MailerError(Exception):
    """No se pudo enviar el correo (el mensaje nunca incluye la clave)."""


@dataclass(frozen=True)
class Email:
    to: str
    subject: str
    body: str


class Mailer(Protocol):
    """Lo único que la aplicación necesita para mandar un correo."""

    def send(self, email: Email) -> None: ...


@dataclass
class OutboxMailer:
    """Buzón de prueba: guarda los correos; con echo=True, también los imprime."""

    echo: bool = False
    sent: list[Email] = field(default_factory=list)

    def send(self, email: Email) -> None:
        self.sent.append(email)
        if self.echo:
            # Solo en local: el enlace aparece en la terminal del servidor.
            # flush=True: que aparezca enseguida aunque la salida vaya a un archivo.
            print(f"[correo de prueba] para {email.to}: {email.subject}\n{email.body}\n", flush=True)


@dataclass
class ResendMailer:
    """Envía el correo con Resend.

    api_key: la clave de Resend (repr=False: no aparece al imprimir el objeto).
    sender: el remitente verificado en Resend, p. ej. "Genevieve <hola@tudominio.com>".
    transport: solo para las pruebas (un Resend falso, sin red).
    """

    api_key: str = field(repr=False)
    sender: str
    timeout: float = 10.0
    transport: httpx.BaseTransport | None = field(default=None, repr=False)

    def __post_init__(self) -> None:
        if not self.api_key or not self.sender:
            raise MailerError("faltan RESEND_API_KEY o GENEVIEVE_MAIL_FROM")

    def send(self, email: Email) -> None:
        payload = {"from": self.sender, "to": [email.to], "subject": email.subject, "text": email.body}
        try:
            with httpx.Client(timeout=self.timeout, transport=self.transport) as client:
                response = client.post(RESEND_URL, json=payload,
                                       headers={"Authorization": f"Bearer {self.api_key}"})
        except httpx.HTTPError as error:
            # Solo el tipo de error: ni la clave ni el correo de la artista.
            raise MailerError(f"no se pudo hablar con Resend ({type(error).__name__})") from None
        if response.status_code >= 400:
            # El cuerpo de Resend explica el problema (p. ej. dominio sin verificar) y no trae la clave.
            raise MailerError(f"Resend respondió {response.status_code}: {response.text[:200]}")
