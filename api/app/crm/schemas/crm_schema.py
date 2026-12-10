"""Schemas de lectura del CRM: bandeja, embudos y oportunidades.

El dinero (`valor`, `suma_valores`) se serializa como string, igual
que en billing: Decimal nunca sale como número JSON (float). Los
identificadores que salen son siempre `public_id` (UUID); el `id`
interno no se expone en ningún schema.
"""

from datetime import date, datetime
from decimal import Decimal
from uuid import UUID

from pydantic import field_serializer

from app.core.schemas.base_schema import BaseSchema
from app.crm.enums.crm_enums import (
    CanalConversacion,
    DireccionMensaje,
    EstadoConversacion,
    EstadoMensaje,
    EstadoOportunidad,
)


class ContactoResumen(BaseSchema):
    public_id: UUID
    telefono: str


class ConversacionRespuesta(BaseSchema):
    public_id: UUID
    contacto: ContactoResumen | None
    canal: CanalConversacion
    estado: EstadoConversacion
    asignado_usuario_public_id: UUID | None
    ultimo_mensaje_en: datetime | None
    no_leidos: int
    creado_en: datetime


class ConversacionesPaginadasRespuesta(BaseSchema):
    conversaciones: list[ConversacionRespuesta]
    total: int
    pagina: int
    por_pagina: int


class MensajeRespuesta(BaseSchema):
    public_id: UUID
    direccion: DireccionMensaje
    canal: CanalConversacion
    cuerpo: str
    estado: EstadoMensaje | None
    meta_message_id: str | None
    creado_en: datetime


class ConversacionDetalleRespuesta(BaseSchema):
    conversacion: ConversacionRespuesta
    mensajes: list[MensajeRespuesta]
    total_mensajes: int
    pagina: int
    por_pagina: int


class ResponderConversacionRequest(BaseSchema):
    """Responder desde la bandeja. Una de las dos, no las dos: texto libre
    (dentro de la ventana de 24 h de WhatsApp) o plantilla aprobada
    (siempre, y obligatoria fuera de ventana)."""

    cuerpo: str | None = None
    plantilla_public_id: UUID | None = None


class AsignarConversacionRequest(BaseSchema):
    """Asignar la conversación a un agente del tenant. `None` la deja sin
    asignar."""

    asignado_usuario_public_id: UUID | None = None


class CambiarEstadoConversacionRequest(BaseSchema):
    estado: EstadoConversacion


class MoverEtapaOportunidadRequest(BaseSchema):
    """Mover la oportunidad a otra etapa, del mismo embudo o de otro
    embudo del tenant. El `estado` se deriva de la etapa destino
    (ganada/perdida si es terminal)."""

    etapa_public_id: UUID


class EtapaEmbudoRespuesta(BaseSchema):
    public_id: UUID
    nombre: str
    posicion: int
    color: str | None
    es_ganada: bool
    es_perdida: bool


class EmbudoRespuesta(BaseSchema):
    public_id: UUID
    nombre: str
    es_predeterminado: bool
    etapas: list[EtapaEmbudoRespuesta]
    creado_en: datetime


class OportunidadRespuesta(BaseSchema):
    public_id: UUID
    embudo_public_id: UUID
    etapa_public_id: UUID
    etapa_nombre: str
    contacto: ContactoResumen | None
    nombre: str
    valor: Decimal
    moneda: str
    probabilidad: int
    fecha_cierre_esperada: date | None
    proximo_paso: str | None
    estado: EstadoOportunidad
    asignado_usuario_public_id: UUID | None
    creado_en: datetime
    actualizado_en: datetime

    @field_serializer("valor")
    def _serializar_valor(self, valor: Decimal) -> str:
        return str(valor)


class TotalEtapaRespuesta(BaseSchema):
    etapa_public_id: UUID
    cantidad: int
    suma_valores: Decimal

    @field_serializer("suma_valores")
    def _serializar_suma(self, valor: Decimal) -> str:
        return str(valor)


class OportunidadesPaginadasRespuesta(BaseSchema):
    oportunidades: list[OportunidadRespuesta]
    totales_por_etapa: list[TotalEtapaRespuesta]
    total: int
    pagina: int
    por_pagina: int
