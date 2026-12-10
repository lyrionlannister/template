"""Acceso a datos puro de `Mensaje`. Tenant-scoped: todo mensaje
pertenece a un tenant y se lee siempre en su contexto. El hilo de una
conversación se lee en orden cronológico (el más viejo primero)."""

from sqlalchemy import func

from app.core.database.tenant_repository import TenantScopedRepository
from app.crm.models.mensaje_model import Mensaje


class MensajeRepository(TenantScopedRepository[Mensaje]):
    model = Mensaje

    async def listar_por_conversacion(
        self, conversacion_id: int, limite: int, desplazamiento: int
    ) -> list[Mensaje]:
        resultado = await self.session.execute(
            self.scoped()
            .where(Mensaje.conversacion_id == conversacion_id)
            .order_by(Mensaje.creado_en, Mensaje.id)
            .limit(limite)
            .offset(desplazamiento)
        )
        return list(resultado.scalars().all())

    async def contar_por_conversacion(self, conversacion_id: int) -> int:
        resultado = await self.session.execute(
            self.scoped()
            .where(Mensaje.conversacion_id == conversacion_id)
            .with_only_columns(func.count())
        )
        return resultado.scalar_one()
