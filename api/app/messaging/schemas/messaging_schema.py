from datetime import datetime
from uuid import UUID

from app.core.schemas.base_schema import BaseSchema


class ConectarWhatsappRequest(BaseSchema):
    code: str
    waba_id: str
    phone_number_id: str


class ConectarAppPropiaRequest(BaseSchema):
    """Alta manual con la app de Meta del tenant: el tenant entrega a mano
    las credenciales de SU app y de SU número. Los secretos viajan solo en
    el request y se guardan cifrados; la respuesta nunca los devuelve."""

    phone_number_id: str
    waba_id: str
    numero_telefono: str
    token_acceso: str
    app_id_propia: str
    app_secret: str
    verify_token: str


class ConexionWhatsappRespuesta(BaseSchema):
    public_id: UUID
    waba_id: str
    phone_number_id: str
    numero_telefono: str
    origen_app: str
    app_id_propia: str | None
    creado_en: datetime


class EnviarPlantillaRequest(BaseSchema):
    plantilla_public_id: UUID
    contacto_public_id: UUID


class EnvioPlantillaRespuesta(BaseSchema):
    message_id: str


class PlantillaOtpPlataformaCrearRequest(BaseSchema):
    nombre: str
    idioma: str


class PlantillaOtpPlataformaRespuesta(BaseSchema):
    public_id: UUID
    nombre: str
    idioma: str
    estado_meta: str
    creado_en: datetime
