"""Acceso a datos puro de `Tenant`. No es tenant-scoped: es la raíz."""

from uuid import UUID

from sqlalchemy import select

from app.auth.models.tenant_model import Tenant
from app.core.database.repository_base import RepositoryBase


class TenantRepository(RepositoryBase[Tenant]):
    model = Tenant

    async def obtener_por_public_id(self, public_id: UUID) -> Tenant | None:
        """Tenant por su `public_id` (el que sale a la API y a las URLs).
        Sin scope: la raíz no se filtra por tenant."""

        resultado = await self.session.execute(
            select(Tenant).where(Tenant.public_id == public_id)
        )
        return resultado.scalars().first()
