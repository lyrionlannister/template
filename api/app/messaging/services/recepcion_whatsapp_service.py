"""Recepción de mensajes entrantes de WhatsApp (Fase 0 del CRM).

El webhook es público por diseño (la verificación es la firma HMAC, no
una sesión). Resuelve el tenant por la conexión (`phone_number_id` →
tenant), fija el contexto de tenant y delega: el contacto se resuelve o
crea vía `ContactsService`, y la conversación y el mensaje entrante vía
`CrmService`. Este servicio no toca tablas de otros dominios: todo el
cruce es por servicios (import-linter).

`crm_service` llega como parámetro de `procesar_webhook`, no en el
constructor: `crm` depende de `messaging` (el servicio de envío) y si
`messaging/dependencies.py` importara `crm/dependencies.py` para
cablearlo, el ciclo entre los dos módulos de dependencias rompería la
importación. El controlador inyecta ambos servicios y los une aquí.

Reglas de robustez del webhook (Meta reintenta lo que no devuelve 2xx):

- Firma inválida o JSON inválido: se rechaza (401 / 400). Es un error
  del llamador, no un reintento útil.
- `phone_number_id` sin conexión en Pulso, mensaje sin remitente o
  teléfono no E.164: se ignora ese mensaje, se registra y se sigue con
  el resto del lote. Un mensaje que no se puede enrutar no debe tumbar
  los demás ni provocar reintentos de Meta.
- Los `statuses` (entregado / leído) se ignoran en este incremento: la
  conciliación de estados de entrega es otro webhook, no este.
- El commit es uno solo al final del lote: o entran todos los mensajes
  del payload, o ninguno.
"""

import hashlib
import hmac
import json
import logging
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.contacts.exceptions import (
    TelefonoInvalidoError,
    TelefonoSinCodigoDePaisError,
)
from app.contacts.services.contacts_service import ContactsService
from app.contacts.utils.telefono_utils import normalizar_telefono_e164
from app.core.config.settings import get_settings
from app.core.database.tenant_context import set_current_tenant
from app.crm.enums.crm_enums import CanalConversacion
from app.crm.services.crm_service import CrmService
from app.messaging.exceptions import (
    FirmaWebhookInvalidaError,
    PayloadWebhookInvalidoError,
)
from app.messaging.repositories.conexion_whatsapp_repository import (
    ConexionWhatsappRepository,
)

logger = logging.getLogger("pulso.messaging.webhook")

# Texto que se guarda cuando el entrante no trae cuerpo legible. La
# descarga de medios (imagen / audio / documento) es un incremento
# aparte: la bandeja muestra qué tipo de mensaje llegó, no el archivo.
_TEXTO_POR_TIPO_SIN_CUERPO = {
    "image": "[imagen]",
    "video": "[video]",
    "document": "[documento]",
    "audio": "[audio]",
    "sticker": "[sticker]",
}


class RecepcionWhatsappService:
    def __init__(
        self,
        session: AsyncSession,
        conexion_repository: ConexionWhatsappRepository,
        contacts_service: ContactsService,
    ):
        self.session = session
        self.conexion_repository = conexion_repository
        self.contacts_service = contacts_service

    def verificar_firma(self, cuerpo_crudo: bytes, firma: str | None) -> bool:
        """HMAC-SHA256 del cuerpo crudo con el app secret de Meta
        (`META_APP_SECRET`), comparado en tiempo constante. La firma de
        Meta viene como `sha256=<hex>`."""

        if not firma:
            return False
        secreto = get_settings().messaging.meta_app_secret.get_secret_value()
        esperado = (
            "sha256="
            + hmac.new(secreto.encode(), cuerpo_crudo, hashlib.sha256).hexdigest()
        )
        return hmac.compare_digest(firma, esperado)

    async def procesar_webhook(
        self,
        cuerpo_crudo: bytes,
        firma: str | None,
        crm_service: CrmService,
    ) -> int:
        """Verifica la firma, parsea el payload y guarda los mensajes
        entrantes. Devuelve cuántos mensajes se procesaron. Hace un solo
        commit al final del lote."""

        if not self.verificar_firma(cuerpo_crudo, firma):
            raise FirmaWebhookInvalidaError(
                "La firma X-Hub-Signature-256 no coincide con el app secret."
            )
        try:
            payload = json.loads(cuerpo_crudo.decode("utf-8")) if cuerpo_crudo else {}
        except (UnicodeDecodeError, json.JSONDecodeError) as error:
            raise PayloadWebhookInvalidoError(
                "El cuerpo del webhook no es JSON válido."
            ) from error
        if not isinstance(payload, dict):
            raise PayloadWebhookInvalidoError(
                "El cuerpo del webhook no es un objeto JSON."
            )

        procesados = 0
        for entrada in payload.get("entry", []) or []:
            for cambio in (entrada or {}).get("changes", []) or []:
                procesados += await self._procesar_cambio(
                    (cambio or {}).get("value", {}) or {}, crm_service
                )
        await self.session.commit()
        if procesados:
            logger.info(
                "webhook whatsapp: %d mensajes entrantes procesados", procesados
            )
        return procesados

    async def _procesar_cambio(
        self, valor: dict[str, Any], crm_service: CrmService
    ) -> int:
        """Un `change` de Meta: los mensajes entrantes viven en
        `value.messages`. Sin mensajes (p. ej. solo `statuses`) no hay
        nada que hacer."""

        mensajes = valor.get("messages")
        if not mensajes:
            return 0
        metadata = valor.get("metadata") or {}
        phone_number_id = metadata.get("phone_number_id")
        if not phone_number_id:
            logger.warning(
                "webhook whatsapp: cambio sin phone_number_id en metadata; se ignora"
            )
            return 0
        conexion = await self.conexion_repository.obtener_por_phone_number_id(
            phone_number_id
        )
        if conexion is None:
            logger.warning(
                "webhook whatsapp: phone_number_id %s sin conexión en Pulso; "
                "se ignora",
                phone_number_id,
            )
            return 0

        procesados = 0
        with set_current_tenant(conexion.tenant_id):
            for mensaje in mensajes:
                if await self._procesar_mensaje(
                    mensaje or {}, crm_service, conexion.tenant_id
                ):
                    procesados += 1
        return procesados

    async def _procesar_mensaje(
        self, mensaje: dict[str, Any], crm_service: CrmService, tenant_id: int
    ) -> bool:
        """Un mensaje entrante: resuelve o crea el contacto por teléfono
        E.164 y registra el mensaje en la conversación. Devuelve False si
        el mensaje no se pudo enrutar (se ignora, no tumba el lote)."""

        remitente = mensaje.get("from")
        meta_message_id = mensaje.get("id")
        if not remitente or not meta_message_id:
            logger.warning(
                "webhook whatsapp: mensaje sin remitente o sin id; se ignora"
            )
            return False
        telefono_crudo = remitente if remitente.startswith("+") else "+" + remitente
        try:
            telefono = normalizar_telefono_e164(telefono_crudo)
        except (TelefonoSinCodigoDePaisError, TelefonoInvalidoError):
            logger.warning(
                "webhook whatsapp: remitente %s no es E.164 válido; se ignora",
                remitente,
            )
            return False

        contacto = await self.contacts_service.obtener_o_crear_por_telefono(telefono)
        await crm_service.registrar_mensaje_entrante(
            tenant_id=tenant_id,
            contacto_id=contacto.id,
            canal=CanalConversacion.whatsapp,
            cuerpo=self._extraer_cuerpo(mensaje),
            meta_message_id=meta_message_id,
        )
        return True

    @staticmethod
    def _extraer_cuerpo(mensaje: dict[str, Any]) -> str:
        """Texto del entrante. Texto libre para `text`; caption para
        imagen / video / documento; marcador con el tipo para el resto
        (audio, sticker, ubicación, etc.)."""

        tipo = mensaje.get("type")
        if tipo == "text":
            cuerpo = (mensaje.get("text") or {}).get("body")
            if cuerpo:
                return cuerpo
        elif tipo in ("image", "video", "document"):
            contenido = mensaje.get(tipo) or {}
            caption = contenido.get("caption")
            if caption:
                return caption
        if isinstance(tipo, str) and tipo in _TEXTO_POR_TIPO_SIN_CUERPO:
            return _TEXTO_POR_TIPO_SIN_CUERPO[tipo]
        if isinstance(tipo, str) and tipo:
            return f"[{tipo}]"
        return "[mensaje]"
