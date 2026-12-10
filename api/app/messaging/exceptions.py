class NumeroYaConectadoError(ValueError):
    """El número ya está conectado a otra organización."""


class ConexionWhatsappNoEncontradaError(ValueError):
    """Esta organización no tiene un número de WhatsApp conectado."""


class VariableFaltanteParaEnvioError(ValueError):
    """El contacto no trae valor para alguna variable de la plantilla."""


class PlantillaOtpPlataformaNoEncontradaError(ValueError):
    """La plantilla de autenticación de WhatsApp de plataforma no existe."""


class CanalNoPermitidoEnSentError(ValueError):
    """El cliente de Sent.dm solo envía sms o rcs -- nunca whatsapp. Ver
    "Garantía: WhatsApp nunca por Sent.dm" en api/CLAUDE.md."""


class FirmaWebhookInvalidaError(ValueError):
    """La firma X-Hub-Signature-256 no coincide con el app secret de Meta."""


class PayloadWebhookInvalidoError(ValueError):
    """El cuerpo del webhook no es JSON válido."""


class TenantWebhookNoEncontradoError(ValueError):
    """El tenant de la URL dinámica del webhook no existe, no tiene una
    conexión de WhatsApp, o su conexión con app propia no tiene las
    credenciales completas."""


class TenantWebhookNoCoincideError(ValueError):
    """El phone_number_id del evento no pertenece al tenant de la URL del
    webhook: la ruta dinámica no sirve para inyectar eventos de otro
    tenant."""
