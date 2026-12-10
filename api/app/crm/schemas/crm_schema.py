"""Schemas de lectura del CRM: bandeja, embudos y oportunidades.

El dinero (`valor`, `suma_valores`) se serializa como string, igual
que en billing: Decimal nunca sale como número JSON (float). Los
identificadores que salen son siempre `public_id` (UUID); el `id`
interno no se expone en ningún schema.
"""

from datetime import date, datetime
from decimal import Decimal
from typing import Self
from uuid import UUID

from pydantic import Field, field_serializer, field_validator, model_validator

from app.core.schemas.base_schema import BaseSchema
from app.crm.enums.crm_enums import (
    CanalConversacion,
    DireccionMensaje,
    EstadoConversacion,
    EstadoMensaje,
    EstadoOportunidad,
    TipoEventoHistorial,
)


def _texto_no_vacio(cls: type, valor: str | None) -> str | None:
    """Recorta el texto; un texto solo con espacios no es contenido.
    Pensada para reutilizarse como `field_validator` (`classmethod`)."""
    if valor is None:
        return None
    valor = valor.strip()
    if not valor:
        raise ValueError("El texto no puede estar vacío.")
    return valor


class ContactoResumen(BaseSchema):
    public_id: UUID
    telefono: str
    variables: dict[str, str] = Field(default_factory=dict)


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


class CrearOportunidadRequest(BaseSchema):
    """Crear una oportunidad. Sin `etapa_public_id` cae en la primera
    etapa del embudo por posición; sin `nombre` usa el teléfono del
    contacto. El `estado` se deriva de la etapa destino."""

    contacto_public_id: UUID
    embudo_public_id: UUID
    etapa_public_id: UUID | None = None
    nombre: str | None = None
    valor: Decimal = Field(ge=0)
    moneda: str = "COP"
    probabilidad: int = Field(default=0, ge=0, le=100)
    fecha_cierre_esperada: date | None = None
    proximo_paso: str | None = None
    asignado_usuario_public_id: UUID | None = None

    _recortar_nombre = field_validator("nombre", mode="after")(
        classmethod(_texto_no_vacio)
    )
    _recortar_proximo_paso = field_validator("proximo_paso", mode="after")(
        classmethod(_texto_no_vacio)
    )

    @field_validator("moneda")
    @classmethod
    def _normalizar_moneda(cls, valor: str) -> str:
        valor = valor.strip().upper()
        if len(valor) != 3 or not valor.isalpha():
            raise ValueError("La moneda debe ser un código ISO 4217 de 3 letras.")
        return valor


class ActualizarOportunidadRequest(BaseSchema):
    """Actualizar una oportunidad. Todo opcional, pero hay que indicar al
    menos un campo. Con `etapa_public_id` la oportunidad cambia también
    de embudo (al embudo de la etapa) y su `estado` se deriva de la
    etapa, igual que al moverla. Los campos nulos explícitos
    (`fecha_cierre_esperada`, `proximo_paso`,
    `asignado_usuario_public_id`) limpian el valor."""

    nombre: str | None = None
    valor: Decimal | None = Field(default=None, ge=0)
    probabilidad: int | None = Field(default=None, ge=0, le=100)
    fecha_cierre_esperada: date | None = None
    proximo_paso: str | None = None
    asignado_usuario_public_id: UUID | None = None
    etapa_public_id: UUID | None = None

    _recortar_nombre = field_validator("nombre", mode="after")(
        classmethod(_texto_no_vacio)
    )
    _recortar_proximo_paso = field_validator("proximo_paso", mode="after")(
        classmethod(_texto_no_vacio)
    )

    @model_validator(mode="after")
    def _al_menos_un_campo(self) -> Self:
        if not self.model_fields_set:
            raise ValueError("Indica al menos un campo para actualizar.")
        return self


class CrearEmbudoRequest(BaseSchema):
    """Crear un embudo con sus 6 etapas por defecto (Nuevo, Contactado,
    Propuesta, Negociación, Ganado, Perdido). Si es el primer embudo del
    tenant queda predeterminado aunque no se pida."""

    nombre: str = Field(min_length=1)
    es_predeterminado: bool = False

    _recortar_nombre = field_validator("nombre", mode="after")(
        classmethod(_texto_no_vacio)
    )


class CrearEtapaEmbudoRequest(BaseSchema):
    """Crear una etapa al final del embudo (`posicion` = máx + 1). Una
    etapa no puede ser ganada y perdida a la vez."""

    nombre: str = Field(min_length=1)
    color: str | None = None
    es_ganada: bool = False
    es_perdida: bool = False

    _recortar_nombre = field_validator("nombre", mode="after")(
        classmethod(_texto_no_vacio)
    )

    @model_validator(mode="after")
    def _terminal_unica(self) -> Self:
        if self.es_ganada and self.es_perdida:
            raise ValueError("Una etapa no puede ser ganada y perdida a la vez.")
        return self


class ActualizarEtapaEmbudoRequest(BaseSchema):
    """Actualizar una etapa. Todo opcional, pero hay que indicar al menos
    un campo. Un `color` nulo explícito lo limpia."""

    nombre: str | None = None
    color: str | None = None
    es_ganada: bool | None = None
    es_perdida: bool | None = None

    _recortar_nombre = field_validator("nombre", mode="after")(
        classmethod(_texto_no_vacio)
    )

    @model_validator(mode="after")
    def _al_menos_un_campo_y_terminal_unica(self) -> Self:
        if not self.model_fields_set:
            raise ValueError("Indica al menos un campo para actualizar.")
        if self.es_ganada and self.es_perdida:
            raise ValueError("Una etapa no puede ser ganada y perdida a la vez.")
        return self


class ReordenarEtapasRequest(BaseSchema):
    """Nuevo orden de las etapas del embudo: la lista debe coincidir
    exactamente con sus etapas (las mismas, sin faltar ni sobrar)."""

    etapa_public_ids: list[UUID]


class NotaContactoRespuesta(BaseSchema):
    public_id: UUID
    cuerpo: str
    autor_public_id: UUID | None
    creado_en: datetime
    actualizado_en: datetime


class NotasContactoPaginadasRespuesta(BaseSchema):
    notas: list[NotaContactoRespuesta]
    total: int
    pagina: int
    por_pagina: int


class CrearNotaContactoRequest(BaseSchema):
    """Nota libre sobre un contacto. El autor es el usuario de la sesión
    actual."""

    cuerpo: str = Field(min_length=1)

    _recortar_cuerpo = field_validator("cuerpo", mode="after")(
        classmethod(_texto_no_vacio)
    )


class ActualizarNotaContactoRequest(BaseSchema):
    """Actualizar el cuerpo de una nota. Cualquier usuario del tenant
    puede editarla: la nota sigue registrando a su autor original."""

    cuerpo: str = Field(min_length=1)

    _recortar_cuerpo = field_validator("cuerpo", mode="after")(
        classmethod(_texto_no_vacio)
    )


class EventoHistorialRespuesta(BaseSchema):
    """Un evento de la línea de tiempo del contacto. La línea de tiempo
    es una vista, no una tabla: une mensajes, notas y oportunidades sin
    duplicar datos (dimensionamiento §3).

    Solo los campos del `tipo` del evento traen valor; el resto es
    `None`. El evento de oportunidad es derivado: no hay tabla de
    movimientos, así que la fecha del evento (`creado_en`) es la última
    actualización de la oportunidad, `oportunidad_creado_en` es su
    creación y `es_creacion` dice si el evento es la creación (ambas
    fechas iguales) o una actualización posterior (cambio de etapa,
    de valor, de datos)."""

    tipo: TipoEventoHistorial
    public_id: UUID
    creado_en: datetime
    # Mensaje: de cualquiera de las conversaciones del contacto.
    direccion: DireccionMensaje | None = None
    canal: CanalConversacion | None = None
    cuerpo: str | None = None
    estado_mensaje: EstadoMensaje | None = None
    conversacion_public_id: UUID | None = None
    # Nota: quién la escribió (None si el autor ya no existe).
    autor_public_id: UUID | None = None
    # Nota: última edición, para marcarla como editada cuando difiere
    # de `creado_en` (None en mensajes y oportunidades).
    nota_actualizado_en: datetime | None = None
    # Oportunidad: evento derivado (ver docstring de la clase).
    oportunidad_nombre: str | None = None
    oportunidad_valor: Decimal | None = None
    oportunidad_moneda: str | None = None
    oportunidad_estado: EstadoOportunidad | None = None
    etapa_nombre: str | None = None
    embudo_nombre: str | None = None
    embudo_public_id: UUID | None = None
    es_creacion: bool | None = None
    oportunidad_creado_en: datetime | None = None

    @field_serializer("oportunidad_valor")
    def _serializar_valor_oportunidad(self, valor: Decimal | None) -> str | None:
        return str(valor) if valor is not None else None


class HistorialContactoPaginadoRespuesta(BaseSchema):
    """Línea de tiempo de un contacto, la más reciente primero, con
    paginación como los demás listados."""

    contacto: ContactoResumen
    eventos: list[EventoHistorialRespuesta]
    total: int
    pagina: int
    por_pagina: int
