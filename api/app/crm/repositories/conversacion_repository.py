"""Acceso a datos puro de `Conversacion`. Tenant-scoped: toda
conversación pertenece a un tenant y se lee siempre en su contexto."""

from uuid import UUID

from sqlalchemy import func

from app.core.database.tenant_repository import TenantScopedRepository
from app.crm.enums.crm_enums import CanalConversacion, EstadoConversacion
from app.crm.models.conversacion_model import Conversacion


class ConversacionRepository(TenantScopedRepository[Conversacion]):
    model = Conversacion

    def _query_listado(
        self,
        estado: EstadoConversacion | None,
        asignado: bool | None,
    ):
        query = self.scoped()
        if estado is not None:
            query = query.where(Conversacion.estado == estado)
        if asignado is True:
            query = query.where(Conversacion.asignado_usuario_id.is_not(None))
        elif asignado is False:
            query = query.where(Conversacion.asignado_usuario_id.is_(None))
        return query

    async def obtener_por_public_id(self, public_id: UUID) -> Conversacion | None:
        resultado = await self.session.execute(
            self.scoped().where(Conversacion.public_id == public_id)
        )
        return resultado.scalars().first()

    async def obtener_por_contacto_canal(
        self, contacto_id: int, canal: CanalConversacion
    ) -> Conversacion | None:
        """La conversación única de un contacto en un canal (tenant +
        contacto + canal). La usa la recepción para buscar o crear el
        hilo de un entrante."""

        resultado = await self.session.execute(
            self.scoped().where(
                Conversacion.contacto_id == contacto_id,
                Conversacion.canal == canal,
            )
        )
        return resultado.scalars().first()

    async def obtener_mas_reciente_por_contacto(
        self, contacto_id: int
    ) -> Conversacion | None:
        """La conversación más reciente de un contacto, cualquier canal:
        la última con actividad (`ultimo_mensaje_en`); sin actividad,
        la creada más tarde. La usa el historial 360° del contacto."""

        resultado = await self.session.execute(
            self.scoped()
            .where(Conversacion.contacto_id == contacto_id)
            .order_by(
                Conversacion.ultimo_mensaje_en.desc().nulls_last(),
                Conversacion.creado_en.desc(),
                Conversacion.id.desc(),
            )
            .limit(1)
        )
        return resultado.scalars().first()

    async def listar(
        self,
        limite: int,
        desplazamiento: int,
        estado: EstadoConversacion | None = None,
        asignado: bool | None = None,
    ) -> list[Conversacion]:
        resultado = await self.session.execute(
            self._query_listado(estado, asignado)
            .order_by(
                Conversacion.ultimo_mensaje_en.desc().nulls_last(),
                Conversacion.id.desc(),
            )
            .limit(limite)
            .offset(desplazamiento)
        )
        return list(resultado.scalars().all())

    async def contar(
        self,
        estado: EstadoConversacion | None = None,
        asignado: bool | None = None,
    ) -> int:
        resultado = await self.session.execute(
            self._query_listado(estado, asignado).with_only_columns(func.count())
        )
        return resultado.scalar_one()
