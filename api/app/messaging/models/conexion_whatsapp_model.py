"""Conexión de WhatsApp de un tenant, resultado de Embedded Signup: el
número que el tenant conectó con su propia cuenta de WhatsApp Business, y
el token de acceso de Meta para enviar en su nombre -- cifrado en reposo,
nunca en claro (ver `app.core.security.credenciales_cipher`).

`phone_number_id` es único GLOBAL (Meta lo asigna único en toda la
plataforma, no por tenant): la constraint sin `tenant_id` es intencional,
así se detecta que un número ya fue reclamado por otro tenant.

`origen_app` dice de qué app de Meta cuelga el número. Con `pulso` (el
default) el número vive bajo la app de Pulso y el webhook es la URL única
(`/webhooks/whatsapp`, firma con el app secret global). Con `propia` el
tenant usa SU propia app de Meta: `app_secret_cifrado` y
`verify_token_cifrado` son SUS credenciales de app (cifradas en reposo,
igual que el token de acceso) y el webhook es la URL dinámica con su
`public_id` (`/webhooks/whatsapp/{tenant_public_id}`). Un tenant usa un
solo origen para todos sus números: si mezcla, la URL dinámica resuelve
con la primera conexión y el resto queda sin verificar."""

from sqlalchemy import Enum, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database.base import Base, IdMixin, TenantScopedMixin, TimestampMixin
from app.messaging.enums.messaging_enums import OrigenAppConexion


class ConexionWhatsapp(Base, IdMixin, TenantScopedMixin, TimestampMixin):
    __tablename__ = "conexiones_whatsapp"
    __table_args__ = (
        UniqueConstraint(
            "phone_number_id", name="uq_conexiones_whatsapp_phone_number_id"
        ),
    )

    waba_id: Mapped[str] = mapped_column("waba_id", String(50), nullable=False)
    phone_number_id: Mapped[str] = mapped_column(
        "phone_number_id", String(50), nullable=False
    )
    numero_telefono: Mapped[str] = mapped_column(
        "numero_telefono", String(20), nullable=False
    )
    token_acceso_cifrado: Mapped[str] = mapped_column(
        "token_acceso_cifrado", Text, nullable=False
    )
    origen_app: Mapped[OrigenAppConexion] = mapped_column(
        "origen_app",
        Enum(OrigenAppConexion, name="origen_app_conexion"),
        nullable=False,
        default=OrigenAppConexion.pulso,
    )
    app_id_propia: Mapped[str | None] = mapped_column(
        "app_id_propia", String(50), nullable=True
    )
    app_secret_cifrado: Mapped[str | None] = mapped_column(
        "app_secret_cifrado", Text, nullable=True
    )
    verify_token_cifrado: Mapped[str | None] = mapped_column(
        "verify_token_cifrado", Text, nullable=True
    )
