"""Mensaje de una conversación (entrante o saliente).

`plantilla_id` solo aplica a salientes enviados por plantilla (nullable).
`meta_message_id` es el identificador de Meta para el envío (nullable:
SMS/RCS no lo tienen); se indexa porque el webhook de entrega lo usa
para conciliar el estado. `estado` es el estado de entrega del saliente;
un entrante no tiene estado de entrega (NULL) hasta que se marca leído.
"""

from sqlalchemy import BigInteger, Enum, ForeignKey, ForeignKeyConstraint, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database.base import Base, IdMixin, TenantScopedMixin, TimestampMixin
from app.crm.enums.crm_enums import (
    CanalConversacion,
    DireccionMensaje,
    EstadoMensaje,
)


class Mensaje(Base, IdMixin, TenantScopedMixin, TimestampMixin):
    __tablename__ = "mensajes"
    __table_args__ = (ForeignKeyConstraint(["tenant_id"], ["tenants.id"]),)

    conversacion_id: Mapped[int] = mapped_column(
        "conversacion_id",
        BigInteger,
        ForeignKey("conversaciones.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    direccion: Mapped[DireccionMensaje] = mapped_column(
        "direccion", Enum(DireccionMensaje, name="direccion_mensaje"), nullable=False
    )
    canal: Mapped[CanalConversacion] = mapped_column(
        "canal", Enum(CanalConversacion, name="canal_conversacion"), nullable=False
    )
    cuerpo: Mapped[str] = mapped_column("cuerpo", Text, nullable=False)
    plantilla_id: Mapped[int | None] = mapped_column(
        "plantilla_id",
        BigInteger,
        ForeignKey("plantillas.id", ondelete="SET NULL"),
        nullable=True,
    )
    estado: Mapped[EstadoMensaje | None] = mapped_column(
        "estado", Enum(EstadoMensaje, name="estado_mensaje"), nullable=True
    )
    meta_message_id: Mapped[str | None] = mapped_column(
        "meta_message_id", String(100), nullable=True, index=True
    )
