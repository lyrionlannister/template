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
