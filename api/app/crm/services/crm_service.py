"""Lógica del CRM: bandeja, embudos y oportunidades.

El service es quien cruza dominios: las conversaciones y oportunidades
guardan solo el `contacto_id` interno, así que el contacto (teléfono y
`public_id`) se resuelve vía `ContactsService.listar_por_ids` y el
usuario asignado vía `AuthService.obtener_usuario` -- nunca importando
`Contacto` ni `Usuario` directo (lo prohíbe import-linter). La
resolución se hace por lotes de ids distintos: un `listar_por_ids` por
contacto distinto (ese método no devuelve el id interno, así que no se
puede mapear un lote entero; se documenta como N+1 a optimizar cuando
`ContactsService` exponga un mapa por id interno).

El envío sale por `EnvioMensajeService` (messaging): el CRM nunca
importa sus clientes ni toca sus tablas. La ventana de 24 h de WhatsApp
se mide desde el último mensaje ENTRANTE (solo el contacto abre la
ventana; una respuesta propia no la extiende).

Los permisos nuevos del dimensionamiento (`inbox.ver`,
`pipeline.ver`) aún no existen en el catálogo de auth (hoy solo hay
roles administrador/miembro): la lectura y la escritura quedan abiertas
a cualquier usuario autenticado del tenant, con el filtro de tenant de
`TenantScopedRepository`. Cuando el catálogo tenga esos permisos, se
chequean aquí, como `ContactsService` chequea el rol administrador.

`registrar_mensaje_entrante` no hace commit: el webhook commitea el
lote completo. Los métodos de la bandeja (`responder`, `asignar`,
`cambiar_estado`, `marcar_leido`) sí commitean: son una sola operación
por petición.
"""

from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.services.auth_service import AuthService
from app.contacts.exceptions import ContactoNoEncontradoError
from app.contacts.schemas.contacto_schema import ContactoRespuesta
from app.contacts.services.contacts_service import ContactsService
from app.crm.enums.crm_enums import (
    CanalConversacion,
    DireccionMensaje,
    EstadoConversacion,
    EstadoMensaje,
    EstadoOportunidad,
)
from app.crm.exceptions import (
    ConversacionNoEncontradaError,
    EmbudoNoEncontradoError,
    EtapaEmbudoNoEncontradaError,
    EtapaNoPerteneceAlEmbudoError,
    FueraDeVentanaError,
    OportunidadNoEncontradaError,
    PlantillaCanalNoCoincideError,
    RespuestaSinContenidoError,
    TextoLibreNoSoportadoError,
    UsuarioNoEncontradoError,
)
from app.crm.models.conversacion_model import Conversacion
from app.crm.models.embudo_model import Embudo
from app.crm.models.etapa_embudo_model import EtapaEmbudo
from app.crm.models.mensaje_model import Mensaje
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
from app.messaging.services.envio_mensaje_service import EnvioMensajeService
from app.templates.services.templates_service import TemplatesService

# Ventana de servicio al cliente de WhatsApp: 24 h desde el último
# mensaje del contacto. Fuera de ella solo vale plantilla aprobada.
_VENTANA_WHATSAPP_SEGUNDOS = 24 * 60 * 60


def _extraer_message_id(resultado: dict) -> str | None:
    """Id del mensaje en el proveedor (`messages[0].id` en Meta). A la
    defensiva: si el proveedor no lo trae, se guarda None en vez de
    romper después de haber enviado."""

    mensajes = resultado.get("messages")
    if isinstance(mensajes, list) and mensajes:
        primer = mensajes[0]
        if isinstance(primer, dict):
            valor = primer.get("id")
            if isinstance(valor, str):
                return valor
    return None


class CrmService:
    def __init__(
        self,
        session: AsyncSession,
        auth_service: AuthService,
        contacts_service: ContactsService,
        envio_service: EnvioMensajeService,
        templates_service: TemplatesService,
        conversacion_repository: ConversacionRepository,
        mensaje_repository: MensajeRepository,
        nota_contacto_repository: NotaContactoRepository,
        embudo_repository: EmbudoRepository,
        etapa_embudo_repository: EtapaEmbudoRepository,
        oportunidad_repository: OportunidadRepository,
    ):
        self.session = session
        self.auth_service = auth_service
        self.contacts_service = contacts_service
        self.envio_service = envio_service
        self.templates_service = templates_service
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

    async def registrar_mensaje_entrante(
        self,
        tenant_id: int,
        contacto_id: int,
        canal: CanalConversacion,
        cuerpo: str,
        meta_message_id: str | None,
    ) -> Conversacion:
        """Un mensaje entrante: busca o crea la conversación del contacto
        en ese canal, guarda el mensaje y actualiza la conversación
        (`ultimo_mensaje_en`, `no_leidos` +1, reabrir si estaba cerrada).
        Sin commit: el webhook commitea el lote completo."""

        ahora = datetime.now(UTC)
        conversacion = await self.conversacion_repository.obtener_por_contacto_canal(
            contacto_id, canal
        )
        if conversacion is None:
            conversacion = await self.conversacion_repository.add(
                Conversacion(
                    tenant_id=tenant_id,
                    contacto_id=contacto_id,
                    canal=canal,
                    estado=EstadoConversacion.abierta,
                    ultimo_mensaje_en=ahora,
                    no_leidos=1,
                )
            )
        else:
            conversacion.ultimo_mensaje_en = ahora
            conversacion.no_leidos += 1
            conversacion.estado = EstadoConversacion.abierta
            conversacion = await self.conversacion_repository.update(conversacion)

        await self.mensaje_repository.add(
            Mensaje(
                tenant_id=tenant_id,
                conversacion_id=conversacion.id,
                direccion=DireccionMensaje.entrante,
                canal=canal,
                cuerpo=cuerpo,
                plantilla_id=None,
                estado=None,
                meta_message_id=meta_message_id,
            )
        )
        return conversacion

    async def responder(
        self,
        conversacion_public_id: UUID,
        cuerpo: str | None,
        plantilla_public_id: UUID | None,
    ) -> MensajeRespuesta:
        """Responder desde la bandeja. Con plantilla: se valida que la
        plantilla sea del canal de la conversación y se envía por el
        servicio de envío (que enruta por canal: WhatsApp a Meta, SMS/RCS
        a Sent.dm). Con texto libre: solo WhatsApp y solo dentro de la
        ventana de 24 h desde el último mensaje del contacto; fuera de
        ella, o en SMS/RCS, hay que usar plantilla. El saliente se guarda
        con estado `enviado` y su `meta_message_id`. Responder no cambia
        el estado de la conversación: cerrar o reabrir es explícito.
        Si vienen texto y plantilla a la vez, manda la plantilla."""

        conversacion = await self._obtener_conversacion_o_404(conversacion_public_id)
        contactos = await self._resolver_contactos([conversacion.contacto_id])
        contacto = contactos.get(conversacion.contacto_id)
        if contacto is None:
            raise ContactoNoEncontradoError(
                "El contacto de la conversación ya no existe."
            )

        ahora = datetime.now(UTC)
        if plantilla_public_id is not None:
            plantilla = await self.templates_service.obtener(plantilla_public_id)
            if plantilla.canal.value != conversacion.canal.value:
                raise PlantillaCanalNoCoincideError(
                    f"La plantilla es de canal {plantilla.canal.value}, pero la "
                    f"conversación es de canal {conversacion.canal.value}."
                )
            cuerpo_guardado = await self.templates_service.renderizar(
                plantilla_public_id, contacto.public_id
            )
            resultado = await self.envio_service.enviar_plantilla(
                plantilla_public_id, contacto.public_id
            )
            plantilla_id = plantilla.id
        else:
            if cuerpo is None:
                raise RespuestaSinContenidoError(
                    "La respuesta necesita texto o una plantilla."
                )
            if conversacion.canal != CanalConversacion.whatsapp:
                raise TextoLibreNoSoportadoError(
                    "La respuesta con texto libre solo está disponible para "
                    "WhatsApp; para SMS/RCS usa una plantilla."
                )
            await self._verificar_ventana(conversacion)
            resultado = await self.envio_service.enviar_texto(
                contacto.public_id, cuerpo
            )
            cuerpo_guardado = cuerpo
            plantilla_id = None

        mensaje = await self.mensaje_repository.add(
            Mensaje(
                tenant_id=conversacion.tenant_id,
                conversacion_id=conversacion.id,
                direccion=DireccionMensaje.saliente,
                canal=conversacion.canal,
                cuerpo=cuerpo_guardado,
                plantilla_id=plantilla_id,
                estado=EstadoMensaje.enviado,
                meta_message_id=_extraer_message_id(resultado),
            )
        )
        conversacion.ultimo_mensaje_en = ahora
        await self.conversacion_repository.update(conversacion)
        await self.session.commit()
        return self._a_mensaje_respuesta(mensaje)

    async def asignar(
        self,
        conversacion_public_id: UUID,
        asignado_usuario_public_id: UUID | None,
    ) -> ConversacionRespuesta:
        """Asignar la conversación a un agente del tenant (`None` la deja
        sin asignar). El usuario debe existir y pertenecer al tenant."""

        conversacion = await self._obtener_conversacion_o_404(conversacion_public_id)
        if asignado_usuario_public_id is None:
            conversacion.asignado_usuario_id = None
        else:
            usuario = await self.auth_service.obtener_usuario_por_public_id(
                asignado_usuario_public_id
            )
            if usuario is None:
                raise UsuarioNoEncontradoError(
                    "El usuario no existe o no pertenece a esta organización."
                )
            conversacion.asignado_usuario_id = usuario.id
        conversacion = await self.conversacion_repository.update(conversacion)
        await self.session.commit()
        contactos, usuarios = await self._resolver_contexto([conversacion])
        return self._a_conversacion_respuesta(conversacion, contactos, usuarios)

    async def cambiar_estado(
        self, conversacion_public_id: UUID, estado: EstadoConversacion
    ) -> ConversacionRespuesta:
        """Cerrar o reabrir la conversación. Reabrir no toca `no_leidos`:
        los no leídos se limpian al leer, no al reabrir."""

        conversacion = await self._obtener_conversacion_o_404(conversacion_public_id)
        conversacion.estado = estado
        conversacion = await self.conversacion_repository.update(conversacion)
        await self.session.commit()
        contactos, usuarios = await self._resolver_contexto([conversacion])
        return self._a_conversacion_respuesta(conversacion, contactos, usuarios)

    async def marcar_leido(self, conversacion_public_id: UUID) -> ConversacionRespuesta:
        """Marcar la conversación como leída: `no_leidos` a 0. El GET de
        detalle no tiene este efecto (una lectura no marca): el frontend
        llama aquí cuando el agente abre el hilo."""

        conversacion = await self._obtener_conversacion_o_404(conversacion_public_id)
        conversacion.no_leidos = 0
        conversacion = await self.conversacion_repository.update(conversacion)
        await self.session.commit()
        contactos, usuarios = await self._resolver_contexto([conversacion])
        return self._a_conversacion_respuesta(conversacion, contactos, usuarios)

    async def _obtener_conversacion_o_404(
        self, conversacion_public_id: UUID
    ) -> Conversacion:
        conversacion = await self.conversacion_repository.obtener_por_public_id(
            conversacion_public_id
        )
        if conversacion is None:
            raise ConversacionNoEncontradaError(
                "La conversación no existe o no pertenece a esta organización."
            )
        return conversacion

    async def _verificar_ventana(self, conversacion: Conversacion) -> None:
        """Ventana de 24 h de WhatsApp, medida desde el último mensaje
        ENTRANTE. Sin entrante (nunca escribió el contacto) no hay
        ventana: solo vale plantilla."""

        ultimo_entrante = await self.mensaje_repository.obtener_ultimo_entrante(
            conversacion.id
        )
        if ultimo_entrante is None:
            raise FueraDeVentanaError(
                "El contacto nunca escribió: fuera de la ventana de 24 h, "
                "solo se puede responder con una plantilla aprobada."
            )
        creado_en = ultimo_entrante.creado_en
        if creado_en.tzinfo is None:
            creado_en = creado_en.replace(tzinfo=UTC)
        if (datetime.now(UTC) - creado_en).total_seconds() > _VENTANA_WHATSAPP_SEGUNDOS:
            raise FueraDeVentanaError(
                "Fuera de la ventana de 24 h de WhatsApp: solo se puede "
                "responder con una plantilla aprobada."
            )

    def _a_mensaje_respuesta(self, mensaje: Mensaje) -> MensajeRespuesta:
        return MensajeRespuesta(
            public_id=mensaje.public_id,
            direccion=mensaje.direccion,
            canal=mensaje.canal,
            cuerpo=mensaje.cuerpo,
            estado=mensaje.estado,
            meta_message_id=mensaje.meta_message_id,
            creado_en=mensaje.creado_en,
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

    async def mover_etapa(
        self, oportunidad_public_id: UUID, etapa_public_id: UUID
    ) -> OportunidadRespuesta:
        """Mover la oportunidad a otra etapa de SU embudo. La etapa debe
        pertenecer al mismo embudo; el `estado` se deriva de la etapa
        destino (ganada/perdida si es terminal, abierta si no)."""

        oportunidad = await self.oportunidad_repository.obtener_por_public_id(
            oportunidad_public_id
        )
        if oportunidad is None:
            raise OportunidadNoEncontradaError(
                "La oportunidad no existe o no pertenece a esta organización."
            )
        etapa = await self.etapa_embudo_repository.obtener_por_public_id(
            etapa_public_id
        )
        if etapa is None:
            raise EtapaEmbudoNoEncontradaError(
                "La etapa no existe o no pertenece a esta organización."
            )
        if etapa.embudo_id != oportunidad.embudo_id:
            raise EtapaNoPerteneceAlEmbudoError(
                "La etapa es de otro embudo: una oportunidad solo se mueve "
                "entre etapas de su propio embudo."
            )
        oportunidad.etapa_id = etapa.id
        oportunidad.estado = (
            EstadoOportunidad.ganada
            if etapa.es_ganada
            else (
                EstadoOportunidad.perdida
                if etapa.es_perdida
                else EstadoOportunidad.abierta
            )
        )
        oportunidad = await self.oportunidad_repository.update(oportunidad)
        await self.session.commit()
        embudo = await self.embudo_repository.get_by_id(oportunidad.embudo_id)
        if embudo is None:  # No debería pasar: la FK con CASCADE lo garantiza.
            raise EmbudoNoEncontradoError(
                "El embudo no existe o no pertenece a esta organización."
            )
        etapas = await self.etapa_embudo_repository.listar_por_embudo(embudo.id)
        etapas_por_id = {e.id: e for e in etapas}
        contactos, usuarios = await self._resolver_contactos_oportunidades(
            [oportunidad]
        )
        return self._a_oportunidad_respuesta(
            oportunidad, embudo, etapas_por_id, contactos, usuarios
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
