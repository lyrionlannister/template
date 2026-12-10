"""Acceso a datos puro de `EtapaEmbudo`. Tenant-scoped: toda etapa
pertenece a un tenant y se lee siempre en su contexto."""

from uuid import UUID

from sqlalchemy import func

from app.core.database.tenant_repository import TenantScopedRepository
from app.crm.models.etapa_embudo_model import EtapaEmbudo


class EtapaEmbudoRepository(TenantScopedRepository[EtapaEmbudo]):
    model = EtapaEmbudo

    async def obtener_por_public_id(self, public_id: UUID) -> EtapaEmbudo | None:
        resultado = await self.session.execute(
            self.scoped().where(EtapaEmbudo.public_id == public_id)
        )
        return resultado.scalars().first()

    async def obtener_primera_por_embudo(self, embudo_id: int) -> EtapaEmbudo | None:
        """Primera etapa del embudo por posición: es la etapa destino
        cuando se crea una oportunidad sin indicar etapa."""
        resultado = await self.session.execute(
            self.scoped()
            .where(EtapaEmbudo.embudo_id == embudo_id)
            .order_by(EtapaEmbudo.posicion, EtapaEmbudo.id)
            .limit(1)
        )
        return resultado.scalars().first()

    async def obtener_max_posicion(self, embudo_id: int) -> int | None:
        """Posición mayor del embudo (`None` si no tiene etapas): la
        etapa nueva va en máx + 1."""
        resultado = await self.session.execute(
            self.scoped()
            .where(EtapaEmbudo.embudo_id == embudo_id)
            .with_only_columns(func.max(EtapaEmbudo.posicion))
        )
        return resultado.scalar_one_or_none()

    async def listar_por_embudo(self, embudo_id: int) -> list[EtapaEmbudo]:
        resultado = await self.session.execute(
            self.scoped()
            .where(EtapaEmbudo.embudo_id == embudo_id)
            .order_by(EtapaEmbudo.posicion, EtapaEmbudo.id)
        )
        return list(resultado.scalars().all())

    async def listar_por_embudos(self, embudo_ids: list[int]) -> list[EtapaEmbudo]:
        """Etapas de varios embudos en una sola consulta, ordenadas por
        embudo y posición -- para armar el tablero sin un query por
        embudo."""
        if not embudo_ids:
            return []
        resultado = await self.session.execute(
            self.scoped()
            .where(EtapaEmbudo.embudo_id.in_(embudo_ids))
            .order_by(EtapaEmbudo.embudo_id, EtapaEmbudo.posicion)
        )
        return list(resultado.scalars().all())
