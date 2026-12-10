"""Oportunidad de venta: un negocio que cuelga siempre de un contacto.

`contacto_id` es obligatorio: sin contacto no hay oportunidad. Si el
contacto se borra, la oportunidad NO se borra con él: se cierra como
perdida (lo hace el service; la FK no tiene CASCADE a propósito).
`valor` es Decimal en `moneda` (la moneda del tenant, ISO 4217, 3
letras). `probabilidad` es un entero 0-100 (el service lo valida).
`estado` se deriva de la etapa (`es_ganada` / `es_perdida`): mover la
oportunidad a una etapa terminal cambia su estado, nunca se edita
directo.
"""

from datetime import date

from sqlalchemy import (
    BigInteger,
    Date,
    Enum,
    ForeignKey,
    ForeignKeyConstraint,
    Integer,
    Numeric,
    String,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database.base import Base, IdMixin, TenantScopedMixin, TimestampMixin
from app.crm.enums.crm_enums import EstadoOportunidad


class Oportunidad(Base, IdMixin, TenantScopedMixin, TimestampMixin):
    __tablename__ = "oportunidades"
    __table_args__ = (ForeignKeyConstraint(["tenant_id"], ["tenants.id"]),)

    embudo_id: Mapped[int] = mapped_column(
        "embudo_id",
        BigInteger,
        ForeignKey("embudos.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    etapa_id: Mapped[int] = mapped_column(
        "etapa_id",
        BigInteger,
        ForeignKey("etapas_embudo.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    contacto_id: Mapped[int] = mapped_column(
        "contacto_id",
        BigInteger,
        ForeignKey("contactos.id"),
        nullable=False,
        index=True,
    )
    nombre: Mapped[str] = mapped_column("nombre", String(200), nullable=False)
    valor: Mapped[Numeric] = mapped_column("valor", Numeric(14, 2), nullable=False)
    moneda: Mapped[str] = mapped_column("moneda", String(3), nullable=False)
    probabilidad: Mapped[int] = mapped_column(
        "probabilidad", Integer, nullable=False, default=0
    )
    fecha_cierre_esperada: Mapped[date | None] = mapped_column(
        "fecha_cierre_esperada", Date, nullable=True
    )
    proximo_paso: Mapped[str | None] = mapped_column(
        "proximo_paso", String(300), nullable=True
    )
    estado: Mapped[EstadoOportunidad] = mapped_column(
        "estado",
        Enum(EstadoOportunidad, name="estado_oportunidad"),
        nullable=False,
        default=EstadoOportunidad.abierta,
    )
    asignado_usuario_id: Mapped[int | None] = mapped_column(
        "asignado_usuario_id",
        BigInteger,
        ForeignKey("usuarios.id", ondelete="SET NULL"),
        nullable=True,
    )
