"""Excepciones del dominio crm."""


class ConversacionNoEncontradaError(ValueError):
    """La conversación no existe o no pertenece a esta organización."""


class EmbudoNoEncontradoError(ValueError):
    """El embudo no existe o no pertenece a esta organización."""


class UsuarioNoEncontradoError(ValueError):
    """El usuario no existe o no pertenece a esta organización."""


class RespuestaSinContenidoError(ValueError):
    """La respuesta necesita texto o una plantilla: no se envió nada."""


class FueraDeVentanaError(ValueError):
    """Fuera de la ventana de 24 h de WhatsApp: solo se puede responder
    con una plantilla aprobada por Meta, no con texto libre."""


class PlantillaCanalNoCoincideError(ValueError):
    """La plantilla es de otro canal que la conversación: no se puede
    responder un hilo de WhatsApp con una plantilla de SMS, ni al revés."""


class TextoLibreNoSoportadoError(ValueError):
    """La respuesta con texto libre solo está disponible para WhatsApp;
    para SMS/RCS hay que usar una plantilla en este incremento."""


class OportunidadNoEncontradaError(ValueError):
    """La oportunidad no existe o no pertenece a esta organización."""


class EtapaEmbudoNoEncontradaError(ValueError):
    """La etapa no existe o no pertenece a esta organización."""


class EtapaNoPerteneceAlEmbudoError(ValueError):
    """La etapa es de otro embudo: una oportunidad solo se mueve entre
    etapas de su propio embudo."""
