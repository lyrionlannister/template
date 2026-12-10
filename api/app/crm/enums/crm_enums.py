"""Enumeraciones del dominio crm."""

import enum


class CanalConversacion(enum.StrEnum):
    whatsapp = "whatsapp"
    sms = "sms"
    rcs = "rcs"


class EstadoConversacion(enum.StrEnum):
    abierta = "abierta"
    cerrada = "cerrada"


class DireccionMensaje(enum.StrEnum):
    entrante = "entrante"
    saliente = "saliente"


class EstadoMensaje(enum.StrEnum):
    enviado = "enviado"
    entregado = "entregado"
    leido = "leido"
    fallido = "fallido"


class EstadoOportunidad(enum.StrEnum):
    abierta = "abierta"
    ganada = "ganada"
    perdida = "perdida"


class TipoEventoHistorial(enum.StrEnum):
    """Tipo de evento de la línea de tiempo del contacto: un mensaje de
    cualquiera de sus conversaciones, una nota libre, o una oportunidad
    (evento derivado: no hay tabla de movimientos; la fecha del evento
    es la última actualización de la oportunidad)."""

    mensaje = "mensaje"
    nota = "nota"
    oportunidad = "oportunidad"


class OrdenOportunidad(enum.StrEnum):
    """Orden del listado de oportunidades de un embudo. En cierre, los
    nulos van al final en ambos sentidos."""

    actualizado_desc = "actualizado_desc"
    valor_desc = "valor_desc"
    valor_asc = "valor_asc"
    creado_desc = "creado_desc"
    creado_asc = "creado_asc"
    nombre_asc = "nombre_asc"
    nombre_desc = "nombre_desc"
    cierre_asc = "cierre_asc"
    cierre_desc = "cierre_desc"
