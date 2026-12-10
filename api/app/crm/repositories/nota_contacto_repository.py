"""Acceso a datos puro de `NotaContacto`. Tenant-scoped: toda nota
pertenece a un tenant y se lee siempre en su contexto. Las notas se
leen de la más reciente a la más vieja (historial del contacto)."""

from uuid import UUID

from sqlalchemy import func

from app.core.database.tenant_repository import TenantScopedRepository
from app.crm.models.nota_contacto_model import NotaContacto


class NotaContactoRepository(TenantScopedRepository[NotaContacto]):
    model = NotaContacto

    async def obtener_por_public_id(self, public_id: UUID) -> NotaContacto | None:
        resultado = await self.session.execute(
            self.scoped().where(NotaContacto.public_id == public_id)
        )
        return resultado.scalars().first()

    async def listar_por_contacto(
        self, contacto_id: int, limite: int, desplazamiento: int
    ) -> list[NotaContacto]:
        resultado = await self.session.execute(
            self.scoped()
            .where(NotaContacto.contacto_id == contacto_id)
            .order_by(NotaContacto.creado_en.desc(), NotaContacto.id.desc())
            .limit(limite)
            .offset(desplazamiento)
        )
        return list(resultado.scalars().all())

    async def contar_por_contacto(self, contacto_id: int) -> int:
        resultado = await self.session.execute(
            self.scoped()
            .where(NotaContacto.contacto_id == contacto_id)
            .with_only_columns(func.count())
        )
        return resultado.scalar_one()
