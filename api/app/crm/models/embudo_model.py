"""Embudo de ventas (pipeline): un tablero Kanban con etapas.

`es_predeterminado` marca el embudo que se ofrece por defecto al crear
una oportunidad; solo puede haber uno por tenant (lo garantiza el
service al crear o marcar un predeterminado, no una constraint: un
índice único parcial no viaja bien con la forma en que Alembic
autogenera en este repo).
"""

from sqlalchemy import Boolean, ForeignKeyConstraint, String
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database.base import Base, IdMixin, TenantScopedMixin, TimestampMixin


class Embudo(Base, IdMixin, TenantScopedMixin, TimestampMixin):
    __tablename__ = "embudos"
    __table_args__ = (ForeignKeyConstraint(["tenant_id"], ["tenants.id"]),)

    nombre: Mapped[str] = mapped_column("nombre", String(150), nullable=False)
    es_predeterminado: Mapped[bool] = mapped_column(
        "es_predeterminado", Boolean, nullable=False, default=False
    )
