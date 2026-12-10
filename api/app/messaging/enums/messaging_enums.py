"""Enumeraciones del dominio messaging."""

import enum


class OrigenAppConexion(enum.StrEnum):
    """De qué app de Meta cuelga la conexión de WhatsApp del tenant.

    `pulso`: el número se conectó a la app de Pulso (Embedded Signup o
    vinculación manual con el token de la app de Pulso). El webhook es la
    URL única de Pulso y la firma se verifica con el app secret global.
    `propia`: el tenant usa SU propia app de Meta. El webhook es la URL
    dinámica con su `public_id` y la firma se verifica con SU app secret.
    """

    pulso = "pulso"
    propia = "propia"
