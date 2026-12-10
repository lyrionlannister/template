"""Nota libre sobre un contacto, escrita por un usuario del tenant.

Las notas alimentan el historial 360° del contacto. Si el usuario autor
se elimina, la nota se conserva sin autor (`SET NULL`).
"""

from sqlalchemy import BigInteger, ForeignKey, ForeignKeyConstraint, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database.base import Base, IdMixin, TenantScopedMixin, TimestampMixin


class NotaContacto(Base, IdMixin, TenantScopedMixin, TimestampMixin):
    __tablename__ = "notas_contacto"
    __table_args__ = (ForeignKeyConstraint(["tenant_id"], ["tenants.id"]),)

    contacto_id: Mapped[int] = mapped_column(
        "contacto_id",
        BigInteger,
        ForeignKey("contactos.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    usuario_id: Mapped[int | None] = mapped_column(
        "usuario_id",
        BigInteger,
        ForeignKey("usuarios.id", ondelete="SET NULL"),
        nullable=True,
    )
    cuerpo: Mapped[str] = mapped_column("cuerpo", Text, nullable=False)
