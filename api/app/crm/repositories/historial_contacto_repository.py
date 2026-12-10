"""Línea de tiempo de un contacto: vista, no tabla.

Une en una sola consulta (UNION ALL) los mensajes de todas las
conversaciones del contacto, sus notas y sus oportunidades, ordenados
de la más reciente a la más vieja. No duplica datos: cada evento es
una fila de su tabla de origen (dimensionamiento §3).

El evento de oportunidad es derivado: no hay tabla de movimientos,
así que su fecha es la última actualización de la oportunidad
(`actualizado_en`) y `es_creacion` dice si esa fecha es también su
creación (sin movimientos posteriores) o una actualización (cambio de
etapa, de valor o de datos).

Cada rama filtra por tenant: la línea de tiempo de un contacto nunca
mezcla eventos de otro tenant. No hereda de
`TenantScopedRepository` porque no hay un único modelo: el filtro de
tenant se aplica explícito en cada rama.
"""

from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from uuid import UUID

from sqlalchemy import func, literal, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database.tenant_context import get_current_tenant_id
from app.crm.enums.crm_enums import (
    CanalConversacion,
    DireccionMensaje,
    EstadoMensaje,
    EstadoOportunidad,
    TipoEventoHistorial,
)
from app.crm.models.conversacion_model import Conversacion
from app.crm.models.embudo_model import Embudo
from app.crm.models.etapa_embudo_model import EtapaEmbudo
from app.crm.models.mensaje_model import Mensaje
from app.crm.models.nota_contacto_model import NotaContacto
from app.crm.models.oportunidad_model import Oportunidad


@dataclass
class EventoHistorial:
    """Una fila de la unión. Solo los campos del `tipo` del evento
    traen valor; el resto es `None`. `orden_id` es el id interno de la
    fila de origen y solo desempata eventos con la misma fecha."""

    tipo: TipoEventoHistorial
    public_id: UUID
    creado_en: datetime
    orden_id: int
    direccion: DireccionMensaje | None
    canal: CanalConversacion | None
    cuerpo: str | None
    estado_mensaje: EstadoMensaje | None
    conversacion_public_id: UUID | None
    autor_usuario_id: int | None
    nota_actualizado_en: datetime | None
    oportunidad_nombre: str | None
    oportunidad_valor: Decimal | None
    oportunidad_moneda: str | None
    oportunidad_estado: EstadoOportunidad | None
    etapa_nombre: str | None
    embudo_nombre: str | None
    embudo_public_id: UUID | None
    es_creacion: bool | None
    oportunidad_creado_en: datetime | None


class HistorialContactoRepository:
    def __init__(self, session: AsyncSession):
        self.session = session

    def _union_por_contacto(self, contacto_id: int, tenant_id: int):
        """Las tres ramas con las mismas columnas, en el mismo orden.
        Los `literal(None)` de las ramas que no usan una columna toman
        su tipo de la rama que sí la usa (Postgres resuelve el NULL sin
        tipo en la UNION)."""
        mensajes = (
            select(
                literal(TipoEventoHistorial.mensaje.value).label("tipo"),
                Mensaje.public_id.label("public_id"),
                Mensaje.creado_en.label("creado_en"),
                Mensaje.id.label("orden_id"),
                Mensaje.direccion.label("direccion"),
                Mensaje.canal.label("canal"),
                Mensaje.cuerpo.label("cuerpo"),
                Mensaje.estado.label("estado_mensaje"),
                Conversacion.public_id.label("conversacion_public_id"),
                literal(None).label("autor_usuario_id"),
                literal(None).label("nota_actualizado_en"),
                literal(None).label("oportunidad_nombre"),
                literal(None).label("oportunidad_valor"),
                literal(None).label("oportunidad_moneda"),
                literal(None).label("oportunidad_estado"),
                literal(None).label("etapa_nombre"),
                literal(None).label("embudo_nombre"),
                literal(None).label("embudo_public_id"),
                literal(None).label("es_creacion"),
                literal(None).label("oportunidad_creado_en"),
            )
            .select_from(Mensaje)
            .join(Conversacion, Conversacion.id == Mensaje.conversacion_id)
            .where(
                Mensaje.tenant_id == tenant_id,
                Conversacion.tenant_id == tenant_id,
                Conversacion.contacto_id == contacto_id,
            )
        )
        notas = (
            select(
                literal(TipoEventoHistorial.nota.value).label("tipo"),
                NotaContacto.public_id.label("public_id"),
                NotaContacto.creado_en.label("creado_en"),
                NotaContacto.id.label("orden_id"),
                literal(None).label("direccion"),
                literal(None).label("canal"),
                NotaContacto.cuerpo.label("cuerpo"),
                literal(None).label("estado_mensaje"),
                literal(None).label("conversacion_public_id"),
                NotaContacto.usuario_id.label("autor_usuario_id"),
                NotaContacto.actualizado_en.label("nota_actualizado_en"),
                literal(None).label("oportunidad_nombre"),
                literal(None).label("oportunidad_valor"),
                literal(None).label("oportunidad_moneda"),
                literal(None).label("oportunidad_estado"),
                literal(None).label("etapa_nombre"),
                literal(None).label("embudo_nombre"),
                literal(None).label("embudo_public_id"),
                literal(None).label("es_creacion"),
                literal(None).label("oportunidad_creado_en"),
            )
            .select_from(NotaContacto)
            .where(
                NotaContacto.tenant_id == tenant_id,
                NotaContacto.contacto_id == contacto_id,
            )
        )
        oportunidades = (
            select(
                literal(TipoEventoHistorial.oportunidad.value).label("tipo"),
                Oportunidad.public_id.label("public_id"),
                Oportunidad.actualizado_en.label("creado_en"),
                Oportunidad.id.label("orden_id"),
                literal(None).label("direccion"),
                literal(None).label("canal"),
                literal(None).label("cuerpo"),
                literal(None).label("estado_mensaje"),
                literal(None).label("conversacion_public_id"),
                literal(None).label("autor_usuario_id"),
                literal(None).label("nota_actualizado_en"),
                Oportunidad.nombre.label("oportunidad_nombre"),
                Oportunidad.valor.label("oportunidad_valor"),
                Oportunidad.moneda.label("oportunidad_moneda"),
                Oportunidad.estado.label("oportunidad_estado"),
                EtapaEmbudo.nombre.label("etapa_nombre"),
                Embudo.nombre.label("embudo_nombre"),
                Embudo.public_id.label("embudo_public_id"),
                (Oportunidad.actualizado_en == Oportunidad.creado_en).label(
                    "es_creacion"
                ),
                Oportunidad.creado_en.label("oportunidad_creado_en"),
            )
            .select_from(Oportunidad)
            .join(EtapaEmbudo, EtapaEmbudo.id == Oportunidad.etapa_id)
            .join(Embudo, Embudo.id == Oportunidad.embudo_id)
            .where(
                Oportunidad.tenant_id == tenant_id,
                EtapaEmbudo.tenant_id == tenant_id,
                Embudo.tenant_id == tenant_id,
                Oportunidad.contacto_id == contacto_id,
            )
        )
        return mensajes.union_all(notas, oportunidades)

    async def listar_por_contacto(
        self, contacto_id: int, limite: int, desplazamiento: int
    ) -> list[EventoHistorial]:
        sub = self._union_por_contacto(contacto_id, get_current_tenant_id()).subquery()
        consulta = (
            select(sub)
            .order_by(sub.c.creado_en.desc(), sub.c.orden_id.desc())
            .limit(limite)
            .offset(desplazamiento)
        )
        resultado = await self.session.execute(consulta)
        return [self._a_evento(fila) for fila in resultado.all()]

    async def contar_por_contacto(self, contacto_id: int) -> int:
        sub = self._union_por_contacto(contacto_id, get_current_tenant_id()).subquery()
        resultado = await self.session.execute(select(func.count()).select_from(sub))
        return resultado.scalar_one()

    @staticmethod
    def _a_evento(fila) -> EventoHistorial:
        return EventoHistorial(
            tipo=TipoEventoHistorial(fila.tipo),
            public_id=fila.public_id,
            creado_en=fila.creado_en,
            orden_id=fila.orden_id,
            direccion=fila.direccion,
            canal=fila.canal,
            cuerpo=fila.cuerpo,
            estado_mensaje=fila.estado_mensaje,
            conversacion_public_id=fila.conversacion_public_id,
            autor_usuario_id=fila.autor_usuario_id,
            nota_actualizado_en=fila.nota_actualizado_en,
            oportunidad_nombre=fila.oportunidad_nombre,
            oportunidad_valor=fila.oportunidad_valor,
            oportunidad_moneda=fila.oportunidad_moneda,
            oportunidad_estado=fila.oportunidad_estado,
            etapa_nombre=fila.etapa_nombre,
            embudo_nombre=fila.embudo_nombre,
            embudo_public_id=fila.embudo_public_id,
            es_creacion=fila.es_creacion,
            oportunidad_creado_en=fila.oportunidad_creado_en,
        )
