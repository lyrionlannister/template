"""Acceso a datos puro de `Oportunidad`. Tenant-scoped: toda
oportunidad pertenece a un tenant y se lee siempre en su contexto.

`totales_por_etapa` agrega por etapa con un LEFT JOIN desde las etapas:
una etapa sin oportunidades aparece con cantidad 0 y suma 0, no se
omite. La suma es Decimal (Numeric); el `coalesce` evita NULL en
etapas vacías.
"""

from dataclasses import dataclass
from decimal import Decimal
from uuid import UUID

from sqlalchemy import func, select

from app.core.database.tenant_context import get_current_tenant_id
from app.core.database.tenant_repository import TenantScopedRepository
from app.crm.models.etapa_embudo_model import EtapaEmbudo
from app.crm.models.oportunidad_model import Oportunidad


@dataclass
class TotalEtapa:
    etapa_public_id: UUID
    cantidad: int
    suma_valores: Decimal


class OportunidadRepository(TenantScopedRepository[Oportunidad]):
    model = Oportunidad

    async def obtener_por_public_id(self, public_id: UUID) -> Oportunidad | None:
        resultado = await self.session.execute(
            self.scoped().where(Oportunidad.public_id == public_id)
        )
        return resultado.scalars().first()

    async def listar_por_embudo(
        self, embudo_id: int, limite: int, desplazamiento: int
    ) -> list[Oportunidad]:
        resultado = await self.session.execute(
            self.scoped()
            .where(Oportunidad.embudo_id == embudo_id)
            .order_by(Oportunidad.actualizado_en.desc(), Oportunidad.id.desc())
            .limit(limite)
            .offset(desplazamiento)
        )
        return list(resultado.scalars().all())

    async def contar_por_embudo(self, embudo_id: int) -> int:
        resultado = await self.session.execute(
            self.scoped()
            .where(Oportunidad.embudo_id == embudo_id)
            .with_only_columns(func.count())
        )
        return resultado.scalar_one()

    async def totales_por_etapa(self, embudo_id: int) -> list[TotalEtapa]:
        tenant_id = get_current_tenant_id()
        consulta = (
            select(
                EtapaEmbudo.public_id,
                func.count(Oportunidad.id).label("cantidad"),
                func.coalesce(func.sum(Oportunidad.valor), 0).label("suma_valores"),
            )
            .select_from(EtapaEmbudo)
            .outerjoin(Oportunidad, Oportunidad.etapa_id == EtapaEmbudo.id)
            .where(
                EtapaEmbudo.embudo_id == embudo_id,
                EtapaEmbudo.tenant_id == tenant_id,
            )
            .group_by(EtapaEmbudo.public_id, EtapaEmbudo.posicion)
            .order_by(EtapaEmbudo.posicion)
        )
        resultado = await self.session.execute(consulta)
        return [
            TotalEtapa(
                etapa_public_id=fila[0],
                cantidad=fila[1],
                suma_valores=fila[2],
            )
            for fila in resultado.all()
        ]
