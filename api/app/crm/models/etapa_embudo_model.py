"""Etapa de un embudo: una columna del tablero Kanban.

`posicion` ordena las etapas dentro del embudo (única por embudo).
`es_ganada` / `es_perdida` marcan las etapas terminales: una oportunidad
que llega a una etapa ganada queda ganada, y a una perdida queda
perdida. El service garantiza que solo haya una etapa ganada y una
perdida por embudo.
"""

from sqlalchemy import (
    BigInteger,
    Boolean,
    ForeignKey,
    ForeignKeyConstraint,
    Integer,
    String,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database.base import Base, IdMixin, TenantScopedMixin, TimestampMixin


class EtapaEmbudo(Base, IdMixin, TenantScopedMixin, TimestampMixin):
    __tablename__ = "etapas_embudo"
    __table_args__ = (
        ForeignKeyConstraint(["tenant_id"], ["tenants.id"]),
        UniqueConstraint(
            "embudo_id", "posicion", name="uq_etapas_embudo_embudo_posicion"
        ),
    )

    embudo_id: Mapped[int] = mapped_column(
        "embudo_id",
        BigInteger,
        ForeignKey("embudos.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    nombre: Mapped[str] = mapped_column("nombre", String(100), nullable=False)
    posicion: Mapped[int] = mapped_column(
        "posicion", Integer, nullable=False, default=0
    )
    color: Mapped[str | None] = mapped_column("color", String(7), nullable=True)
    es_ganada: Mapped[bool] = mapped_column(
        "es_ganada", Boolean, nullable=False, default=False
    )
    es_perdida: Mapped[bool] = mapped_column(
        "es_perdida", Boolean, nullable=False, default=False
    )
