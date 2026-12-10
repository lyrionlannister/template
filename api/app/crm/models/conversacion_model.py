"""Conversación de la bandeja de entrada: un hilo por contacto y canal.

Un contacto tiene como máximo una conversación por canal (única por
tenant + contacto + canal): la bandeja muestra el hilo completo, no
conversaciones sueltas. El canal es el de la conversación; cada mensaje
hereda ese canal.

`asignado_usuario_id` es quien atiende la conversación hoy (nullable:
sin asignar). Si el usuario se elimina, la conversación queda sin
asignar (`SET NULL`), nunca se borra con él.
"""

from datetime import datetime

from sqlalchemy import (
    BigInteger,
    DateTime,
    Enum,
    ForeignKey,
    ForeignKeyConstraint,
    Integer,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database.base import Base, IdMixin, TenantScopedMixin, TimestampMixin
from app.crm.enums.crm_enums import CanalConversacion, EstadoConversacion


class Conversacion(Base, IdMixin, TenantScopedMixin, TimestampMixin):
    __tablename__ = "conversaciones"
    __table_args__ = (
        ForeignKeyConstraint(["tenant_id"], ["tenants.id"]),
        UniqueConstraint(
            "tenant_id",
            "contacto_id",
            "canal",
            name="uq_conversaciones_tenant_contacto_canal",
        ),
    )

    contacto_id: Mapped[int] = mapped_column(
        "contacto_id",
        BigInteger,
        ForeignKey("contactos.id", ondelete="CASCADE"),
        nullable=False,
    )
    canal: Mapped[CanalConversacion] = mapped_column(
        "canal", Enum(CanalConversacion, name="canal_conversacion"), nullable=False
    )
    estado: Mapped[EstadoConversacion] = mapped_column(
        "estado",
        Enum(EstadoConversacion, name="estado_conversacion"),
        nullable=False,
        default=EstadoConversacion.abierta,
    )
    asignado_usuario_id: Mapped[int | None] = mapped_column(
        "asignado_usuario_id",
        BigInteger,
        ForeignKey("usuarios.id", ondelete="SET NULL"),
        nullable=True,
    )
    ultimo_mensaje_en: Mapped[datetime | None] = mapped_column(
        "ultimo_mensaje_en", DateTime(timezone=True), nullable=True
    )
    no_leidos: Mapped[int] = mapped_column(
        "no_leidos", Integer, nullable=False, default=0
    )
