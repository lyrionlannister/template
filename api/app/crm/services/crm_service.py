"""Lógica de lectura del CRM: bandeja, embudos y oportunidades.

El service es quien cruza dominios: las conversaciones y oportunidades
guardan solo el `contacto_id` interno, así que el contacto (teléfono y
`public_id`) se resuelve vía `ContactsService.listar_por_ids` y el
usuario asignado vía `AuthService.obtener_usuario` -- nunca importando
`Contacto` ni `Usuario` directo (lo prohíbe import-linter). La
resolución se hace por lotes de ids distintos: un `listar_por_ids` por
contacto distinto (ese método no devuelve el id interno, así que no se
puede mapear un lote entero; se documenta como N+1 a optimizar cuando
`ContactsService` exponga un mapa por id interno).

Los permisos nuevos del dimensionamiento (`inbox.ver`,
`pipeline.ver`) aún no existen en el catálogo de auth (hoy solo hay
roles administrador/miembro): la lectura queda abierta a cualquier
usuario autenticado del tenant, con el filtro de tenant de
`TenantScopedRepository`. Cuando el catálogo tenga esos permisos, se
chequean aquí, como `ContactsService` chequea el rol administrador.
"""

from uuid import UUID

from app.auth.services.auth_service import AuthService
from app.contacts.schemas.contacto_schema import ContactoRespuesta
from app.contacts.services.contacts_service import ContactsService
from app.crm.enums.crm_enums import EstadoConversacion
from app.crm.exceptions import (
    ConversacionNoEncontradaError,
    EmbudoNoEncontradoError,
)
from app.crm.models.conversacion_model import Conversacion
from app.crm.models.embudo_model import Embudo
from app.crm.models.etapa_embudo_model import EtapaEmbudo
from app.crm.models.oportunidad_model import Oportunidad
from app.crm.repositories.conversacion_repository import ConversacionRepository
from app.crm.repositories.embudo_repository import EmbudoRepository
from app.crm.repositories.etapa_embudo_repository import EtapaEmbudoRepository
from app.crm.repositories.mensaje_repository import MensajeRepository
from app.crm.repositories.nota_contacto_repository import NotaContactoRepository
from app.crm.repositories.oportunidad_repository import OportunidadRepository
from app.crm.schemas.crm_schema import (
    ContactoResumen,
    ConversacionDetalleRespuesta,
    ConversacionesPaginadasRespuesta,
    ConversacionRespuesta,
    EmbudoRespuesta,
    EtapaEmbudoRespuesta,
    MensajeRespuesta,
    OportunidadesPaginadasRespuesta,
    OportunidadRespuesta,
    TotalEtapaRespuesta,
)


class CrmService:
    def __init__(
        self,
        auth_service: AuthService,
        contacts_service: ContactsService,
        conversacion_repository: ConversacionRepository,
        mensaje_repository: MensajeRepository,
        nota_contacto_repository: NotaContactoRepository,
        embudo_repository: EmbudoRepository,
        etapa_embudo_repository: EtapaEmbudoRepository,
        oportunidad_repository: OportunidadRepository,
    ):
        self.auth_service = auth_service
        self.contacts_service = contacts_service
        self.conversacion_repository = conversacion_repository
        self.mensaje_repository = mensaje_repository
        # Sin uso en este corte de lectura: lo usa el historial 360°
        # (línea de tiempo con notas) del siguiente incremento.
        self.nota_contacto_repository = nota_contacto_repository
        self.embudo_repository = embudo_repository
        self.etapa_embudo_repository = etapa_embudo_repository
        self.oportunidad_repository = oportunidad_repository

    async def listar_conversaciones(
        self,
        pagina: int,
        por_pagina: int,
        estado: EstadoConversacion | None = None,
        asignado: bool | None = None,
    ) -> ConversacionesPaginadasRespuesta:
        total = await self.conversacion_repository.contar(estado, asignado)
        conversaciones = await self.conversacion_repository.listar(
            por_pagina, (pagina - 1) * por_pagina, estado, asignado
        )
        contactos, usuarios = await self._resolver_contexto(conversaciones)
        return ConversacionesPaginadasRespuesta(
            conversaciones=[
                self._a_conversacion_respuesta(c, contactos, usuarios)
                for c in conversaciones
            ],
            total=total,
            pagina=pagina,
            por_pagina=por_pagina,
        )

    async def obtener_conversacion(
        self, public_id: UUID, pagina: int, por_pagina: int
    ) -> ConversacionDetalleRespuesta:
        conversacion = await self.conversacion_repository.obtener_por_public_id(
            public_id
        )
        if conversacion is None:
            raise ConversacionNoEncontradaError(
                "La conversación no existe o no pertenece a esta organización."
            )
        total_mensajes = await self.mensaje_repository.contar_por_conversacion(
            conversacion.id
        )
        mensajes = await self.mensaje_repository.listar_por_conversacion(
            conversacion.id, por_pagina, (pagina - 1) * por_pagina
        )
        contactos, usuarios = await self._resolver_contexto([conversacion])
        return ConversacionDetalleRespuesta(
            conversacion=self._a_conversacion_respuesta(
                conversacion, contactos, usuarios
            ),
            mensajes=[
                MensajeRespuesta(
                    public_id=mensaje.public_id,
                    direccion=mensaje.direccion,
                    canal=mensaje.canal,
                    cuerpo=mensaje.cuerpo,
                    estado=mensaje.estado,
                    meta_message_id=mensaje.meta_message_id,
                    creado_en=mensaje.creado_en,
                )
                for mensaje in mensajes
            ],
            total_mensajes=total_mensajes,
            pagina=pagina,
            por_pagina=por_pagina,
        )

    async def listar_embudos(self) -> list[EmbudoRespuesta]:
        embudos = await self.embudo_repository.listar()
        etapas = await self.etapa_embudo_repository.listar_por_embudos(
            [embudo.id for embudo in embudos]
        )
        etapas_por_embudo: dict[int, list[EtapaEmbudo]] = {}
        for etapa in etapas:
            etapas_por_embudo.setdefault(etapa.embudo_id, []).append(etapa)
        return [
            EmbudoRespuesta(
                public_id=embudo.public_id,
                nombre=embudo.nombre,
                es_predeterminado=embudo.es_predeterminado,
                etapas=[
                    self._a_etapa_respuesta(etapa)
                    for etapa in etapas_por_embudo.get(embudo.id, [])
                ],
                creado_en=embudo.creado_en,
            )
            for embudo in embudos
        ]

    async def listar_oportunidades(
        self, embudo_public_id: UUID, pagina: int, por_pagina: int
    ) -> OportunidadesPaginadasRespuesta:
        embudo = await self.embudo_repository.obtener_por_public_id(embudo_public_id)
        if embudo is None:
            raise EmbudoNoEncontradoError(
                "El embudo no existe o no pertenece a esta organización."
            )
        total = await self.oportunidad_repository.contar_por_embudo(embudo.id)
        oportunidades = await self.oportunidad_repository.listar_por_embudo(
            embudo.id, por_pagina, (pagina - 1) * por_pagina
        )
        etapas = await self.etapa_embudo_repository.listar_por_embudo(embudo.id)
        etapas_por_id = {etapa.id: etapa for etapa in etapas}
        totales = await self.oportunidad_repository.totales_por_etapa(embudo.id)
        contactos, usuarios = await self._resolver_contactos_oportunidades(
            oportunidades
        )
        return OportunidadesPaginadasRespuesta(
            oportunidades=[
                self._a_oportunidad_respuesta(
                    oportunidad, embudo, etapas_por_id, contactos, usuarios
                )
                for oportunidad in oportunidades
            ],
            totales_por_etapa=[
                TotalEtapaRespuesta(
                    etapa_public_id=total_etapa.etapa_public_id,
                    cantidad=total_etapa.cantidad,
                    suma_valores=total_etapa.suma_valores,
                )
                for total_etapa in totales
            ],
            total=total,
            pagina=pagina,
            por_pagina=por_pagina,
        )

    async def _resolver_contexto(
        self, conversaciones: list[Conversacion]
    ) -> tuple[dict[int, ContactoRespuesta], dict[int, UUID]]:
        contactos = await self._resolver_contactos(
            [c.contacto_id for c in conversaciones]
        )
        usuarios = await self._resolver_usuarios(
            [
                c.asignado_usuario_id
                for c in conversaciones
                if c.asignado_usuario_id is not None
            ]
        )
        return contactos, usuarios

    async def _resolver_contactos_oportunidades(
        self, oportunidades: list[Oportunidad]
    ) -> tuple[dict[int, ContactoRespuesta], dict[int, UUID]]:
        contactos = await self._resolver_contactos(
            [o.contacto_id for o in oportunidades]
        )
        usuarios = await self._resolver_usuarios(
            [
                o.asignado_usuario_id
                for o in oportunidades
                if o.asignado_usuario_id is not None
            ]
        )
        return contactos, usuarios

    async def _resolver_contactos(
        self, contacto_ids: list[int]
    ) -> dict[int, ContactoRespuesta]:
        """Un `listar_por_ids` por contacto distinto: ese método devuelve
        `ContactoRespuesta` sin el id interno, así que un lote entero no
        se puede mapear de vuelta. N+1 documentado (ver docstring del
        módulo)."""
        contactos: dict[int, ContactoRespuesta] = {}
        for contacto_id in sorted(set(contacto_ids)):
            respuestas = await self.contacts_service.listar_por_ids([contacto_id])
            if respuestas:
                contactos[contacto_id] = respuestas[0]
        return contactos

    async def _resolver_usuarios(self, usuario_ids: list[int]) -> dict[int, UUID]:
        usuarios: dict[int, UUID] = {}
        for usuario_id in sorted(set(usuario_ids)):
            usuario = await self.auth_service.obtener_usuario(usuario_id)
            if usuario is not None:
                usuarios[usuario_id] = usuario.public_id
        return usuarios

    def _a_conversacion_respuesta(
        self,
        conversacion: Conversacion,
        contactos: dict[int, ContactoRespuesta],
        usuarios: dict[int, UUID],
    ) -> ConversacionRespuesta:
        contacto = contactos.get(conversacion.contacto_id)
        return ConversacionRespuesta(
            public_id=conversacion.public_id,
            contacto=(
                ContactoResumen(
                    public_id=contacto.public_id, telefono=contacto.telefono
                )
                if contacto is not None
                else None
            ),
            canal=conversacion.canal,
            estado=conversacion.estado,
            asignado_usuario_public_id=(
                usuarios.get(conversacion.asignado_usuario_id)
                if conversacion.asignado_usuario_id is not None
                else None
            ),
            ultimo_mensaje_en=conversacion.ultimo_mensaje_en,
            no_leidos=conversacion.no_leidos,
            creado_en=conversacion.creado_en,
        )

    def _a_etapa_respuesta(self, etapa: EtapaEmbudo) -> EtapaEmbudoRespuesta:
        return EtapaEmbudoRespuesta(
            public_id=etapa.public_id,
            nombre=etapa.nombre,
            posicion=etapa.posicion,
            color=etapa.color,
            es_ganada=etapa.es_ganada,
            es_perdida=etapa.es_perdida,
        )

    def _a_oportunidad_respuesta(
        self,
        oportunidad: Oportunidad,
        embudo: Embudo,
        etapas_por_id: dict[int, EtapaEmbudo],
        contactos: dict[int, ContactoRespuesta],
        usuarios: dict[int, UUID],
    ) -> OportunidadRespuesta:
        etapa = etapas_por_id[oportunidad.etapa_id]
        contacto = contactos.get(oportunidad.contacto_id)
        return OportunidadRespuesta(
            public_id=oportunidad.public_id,
            embudo_public_id=embudo.public_id,
            etapa_public_id=etapa.public_id,
            etapa_nombre=etapa.nombre,
            contacto=(
                ContactoResumen(
                    public_id=contacto.public_id, telefono=contacto.telefono
                )
                if contacto is not None
                else None
            ),
            nombre=oportunidad.nombre,
            valor=oportunidad.valor,
            moneda=oportunidad.moneda,
            probabilidad=oportunidad.probabilidad,
            fecha_cierre_esperada=oportunidad.fecha_cierre_esperada,
            proximo_paso=oportunidad.proximo_paso,
            estado=oportunidad.estado,
            asignado_usuario_public_id=(
                usuarios.get(oportunidad.asignado_usuario_id)
                if oportunidad.asignado_usuario_id is not None
                else None
            ),
            creado_en=oportunidad.creado_en,
            actualizado_en=oportunidad.actualizado_en,
        )
