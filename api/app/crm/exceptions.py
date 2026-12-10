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


class EliminarEtapaNoPermitidaError(ValueError):
    """La etapa no se puede eliminar: tiene oportunidades o es la última
    del embudo."""


class EtapasNoCoincidenError(ValueError):
    """La lista de etapas del reorden no coincide con las etapas del
    embudo: falta o sobra alguna, o hay repetidas."""


class NotaContactoNoEncontradaError(ValueError):
    """La nota no existe o no pertenece a este contacto ni a esta
    organización."""
