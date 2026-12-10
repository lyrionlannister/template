"""Acceso a datos puro de `Embudo`. Tenant-scoped: todo embudo
pertenece a un tenant y se lee siempre en su contexto."""

from uuid import UUID

from sqlalchemy import func

from app.core.database.tenant_repository import TenantScopedRepository
from app.crm.models.embudo_model import Embudo


class EmbudoRepository(TenantScopedRepository[Embudo]):
    model = Embudo

    async def obtener_por_public_id(self, public_id: UUID) -> Embudo | None:
        resultado = await self.session.execute(
            self.scoped().where(Embudo.public_id == public_id)
        )
        return resultado.scalars().first()

    async def contar(self) -> int:
        """Embudos del tenant: el primero que se crea queda
        predeterminado aunque no se pida."""
        resultado = await self.session.execute(
            self.scoped().with_only_columns(func.count())
        )
        return resultado.scalar_one()

    async def listar(self) -> list[Embudo]:
        """Todos los embudos del tenant: el predeterminado primero, luego
        por fecha de creación. Un tenant tiene pocos embudos, no se
        pagina."""
        resultado = await self.session.execute(
            self.scoped().order_by(Embudo.es_predeterminado.desc(), Embudo.creado_en)
        )
        return list(resultado.scalars().all())
