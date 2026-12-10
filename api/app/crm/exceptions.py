"""Excepciones del dominio crm."""


class ConversacionNoEncontradaError(ValueError):
    """La conversación no existe o no pertenece a esta organización."""


class EmbudoNoEncontradoError(ValueError):
    """El embudo no existe o no pertenece a esta organización."""
