"""conexion_whatsapp_app_propia

Revision ID: 32e7c423d6d8
Revises: 6f5e2c08bd85
Create Date: 2026-12-10 12:30:00.000000

Soporte para que un tenant use SU propia app de Meta en WhatsApp.

- `origen_app` (enum `origen_app_conexion`): `pulso` por defecto (el
  número vive bajo la app de Pulso, webhook único) o `propia` (el tenant
  usa su propia app de Meta, webhook dinámico con su `public_id`).
- `app_id_propia`: id de la app del tenant en Meta (solo referencia).
- `app_secret_cifrado` y `verify_token_cifrado`: credenciales de la app
  del tenant, cifradas en reposo (mismo patrón que `token_acceso_cifrado`).
  Solo se usan con `origen_app = 'propia'`.
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision: str = "32e7c423d6d8"
down_revision: Union[str, Sequence[str], None] = "6f5e2c08bd85"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    # server_default necesario: ALTER sobre una tabla que ya puede tener
    # filas (las conexiones existentes son todas con la app de Pulso).
    op.add_column(
        "conexiones_whatsapp",
        sa.Column(
            "origen_app",
            sa.Enum("pulso", "propia", name="origen_app_conexion"),
            nullable=False,
            server_default="pulso",
        ),
    )
    op.alter_column("conexiones_whatsapp", "origen_app", server_default=None)
    op.add_column(
        "conexiones_whatsapp",
        sa.Column("app_id_propia", sa.String(length=50), nullable=True),
    )
    op.add_column(
        "conexiones_whatsapp",
        sa.Column("app_secret_cifrado", sa.Text(), nullable=True),
    )
    op.add_column(
        "conexiones_whatsapp",
        sa.Column("verify_token_cifrado", sa.Text(), nullable=True),
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_column("conexiones_whatsapp", "verify_token_cifrado")
    op.drop_column("conexiones_whatsapp", "app_secret_cifrado")
    op.drop_column("conexiones_whatsapp", "app_id_propia")
    op.drop_column("conexiones_whatsapp", "origen_app")
    # Postgres no dropea el tipo ENUM al dropear la columna que lo usa --
    # sin esto, un downgrade seguido de upgrade falla con
    # "type already exists".
    sa.Enum(name="origen_app_conexion").drop(op.get_bind(), checkfirst=True)
