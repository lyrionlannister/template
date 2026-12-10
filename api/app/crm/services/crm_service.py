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

Los permisos del CRM (`inbox.ver`, `inbox.responder`, `pipeline.ver`,
`pipeline.editar`, `oportunidad.mover`) viven en el catálogo de auth
(`app.auth.enums.auth_enums.Permiso`) y se exigen aquí, al inicio de
cada método, como `ContactsService` chequea el rol administrador: el
administrador tiene todos; el miembro tiene todos salvo
`pipeline.editar` (crear/editar embudos, etapas y oportunidades es
solo de admins; el resto solo mueve oportunidades). Sin el permiso, el
service levanta `PermisoInsuficienteError` y la API responde 403.
`registrar_mensaje_entrante` no lleva sesión: lo llama el webhook,
sin usuario, así que no exige permiso.

`registrar_mensaje_entrante` no hace commit: el webhook commitea el
lote completo. Los métodos de escritura (`responder`, `asignar`,
`cambiar_estado`, `marcar_leido`, crear/actualizar oportunidades,
embudos, etapas y notas, eliminar notas) sí commitean: son una sola
operación por petición.

La línea de tiempo del contacto (`obtener_historial_contacto`) es una
vista, no una tabla: une mensajes de todas sus conversaciones, notas
y oportunidades en orden cronológico, sin duplicar datos. El evento de
oportunidad es derivado (no hay tabla de movimientos): su fecha es la
última actualización de la oportunidad y `es_creacion` dice si es la
creación o una actualización posterior.

El tablero de oportunidades (`listar_oportunidades`) filtra por texto
(nombre o teléfono del contacto), etapa, asignado y usuario asignado,
y ordena por actualización, valor, creación, nombre o cierre; el
conteo y los totales por etapa usan el mismo filtro para que columnas
y tarjetas coincidan.
"""

from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.enums.auth_enums import Permiso, tiene_permiso
from app.auth.exceptions import PermisoInsuficienteError
from app.auth.schemas.sesion_schema import SesionUsuario
from app.auth.services.auth_service import AuthService
from app.contacts.exceptions import ContactoNoEncontradoError
from app.contacts.schemas.contacto_schema import ContactoRespuesta
from app.contacts.services.contacts_service import ContactsService
from app.core.database.tenant_context import get_current_tenant_id
from app.crm.enums.crm_enums import (
    CanalConversacion,
    DireccionMensaje,
    EstadoConversacion,
    EstadoMensaje,
    EstadoOportunidad,
    OrdenOportunidad,
)
from app.crm.exceptions import (
    ConversacionNoEncontradaError,
    EliminarEtapaNoPermitidaError,
    EmbudoNoEncontradoError,
    EtapaEmbudoNoEncontradaError,
    EtapasNoCoincidenError,
    FueraDeVentanaError,
    NotaContactoNoEncontradaError,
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
from app.crm.models.nota_contacto_model import NotaContacto
from app.crm.models.oportunidad_model import Oportunidad
from app.crm.repositories.conversacion_repository import ConversacionRepository
from app.crm.repositories.embudo_repository import EmbudoRepository
from app.crm.repositories.etapa_embudo_repository import EtapaEmbudoRepository
from app.crm.repositories.historial_contacto_repository import (
    EventoHistorial,
    HistorialContactoRepository,
)
from app.crm.repositories.mensaje_repository import MensajeRepository
from app.crm.repositories.nota_contacto_repository import NotaContactoRepository
from app.crm.repositories.oportunidad_repository import (
    FiltrosOportunidad,
    OportunidadRepository,
)
from app.crm.schemas.crm_schema import (
    ActualizarEtapaEmbudoRequest,
    ActualizarOportunidadRequest,
    ContactoResumen,
    ConversacionDetalleRespuesta,
    ConversacionesPaginadasRespuesta,
    ConversacionRespuesta,
    CrearEmbudoRequest,
    CrearEtapaEmbudoRequest,
    CrearOportunidadRequest,
    EmbudoRespuesta,
    EtapaEmbudoRespuesta,
    EventoHistorialRespuesta,
    HistorialContactoPaginadoRespuesta,
    MensajeRespuesta,
    NotaContactoRespuesta,
    NotasContactoPaginadasRespuesta,
    OportunidadesPaginadasRespuesta,
    OportunidadRespuesta,
    ReordenarEtapasRequest,
    TotalEtapaRespuesta,
)
from app.messaging.services.envio_mensaje_service import EnvioMensajeService
from app.templates.services.templates_service import TemplatesService

# Ventana de servicio al cliente de WhatsApp: 24 h desde el último
# mensaje del contacto. Fuera de ella solo vale plantilla aprobada.
_VENTANA_WHATSAPP_SEGUNDOS = 24 * 60 * 60

# Etapas por defecto al crear un embudo (dimensionamiento §4): nombre,
# es_ganada, es_perdida. Posiciones 0-5 en este orden.
_ETAPAS_POR_DEFECTO: tuple[tuple[str, bool, bool], ...] = (
    ("Nuevo", False, False),
    ("Contactado", False, False),
    ("Propuesta", False, False),
    ("Negociación", False, False),
    ("Ganado", True, False),
    ("Perdido", False, True),
)

# Página de contactos al resolver un texto de búsqueda a teléfonos:
# el filtro por teléfono rara vez casa con más, pero se pagina hasta
# agotar el total para no perder contactos.
_PAGINA_CONTACTOS_BUSQUEDA = 200


def _exigir_permiso(sesion: SesionUsuario, permiso: Permiso) -> None:
    """403 claro si la sesión no trae el permiso: el rol del usuario no
    lo incluye (`PERMISOS_POR_ROL`)."""
    if not tiene_permiso(sesion.rol, permiso):
        raise PermisoInsuficienteError(
            f"Tu rol ({sesion.rol.value}) no tiene el permiso {permiso.value} "
            "para esta acción del CRM."
        )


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
        historial_contacto_repository: HistorialContactoRepository,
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
        self.nota_contacto_repository = nota_contacto_repository
        self.historial_contacto_repository = historial_contacto_repository
        self.embudo_repository = embudo_repository
        self.etapa_embudo_repository = etapa_embudo_repository
        self.oportunidad_repository = oportunidad_repository

    async def listar_conversaciones(
        self,
        sesion: SesionUsuario,
        pagina: int,
        por_pagina: int,
        estado: EstadoConversacion | None = None,
        asignado: bool | None = None,
    ) -> ConversacionesPaginadasRespuesta:
        _exigir_permiso(sesion, Permiso.inbox_ver)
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
        self, sesion: SesionUsuario, public_id: UUID, pagina: int, por_pagina: int
    ) -> ConversacionDetalleRespuesta:
        _exigir_permiso(sesion, Permiso.inbox_ver)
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
        sesion: SesionUsuario,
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
        _exigir_permiso(sesion, Permiso.inbox_responder)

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
        sesion: SesionUsuario,
        conversacion_public_id: UUID,
        asignado_usuario_public_id: UUID | None,
    ) -> ConversacionRespuesta:
        """Asignar la conversación a un agente del tenant (`None` la deja
        sin asignar). El usuario debe existir y pertenecer al tenant."""
        _exigir_permiso(sesion, Permiso.inbox_responder)

        conversacion = await self._obtener_conversacion_o_404(conversacion_public_id)
        conversacion.asignado_usuario_id = await self._resolver_asignado(
            asignado_usuario_public_id
        )
        conversacion = await self.conversacion_repository.update(conversacion)
        await self.session.commit()
        contactos, usuarios = await self._resolver_contexto([conversacion])
        return self._a_conversacion_respuesta(conversacion, contactos, usuarios)

    async def cambiar_estado(
        self,
        sesion: SesionUsuario,
        conversacion_public_id: UUID,
        estado: EstadoConversacion,
    ) -> ConversacionRespuesta:
        """Cerrar o reabrir la conversación. Reabrir no toca `no_leidos`:
        los no leídos se limpian al leer, no al reabrir."""
        _exigir_permiso(sesion, Permiso.inbox_responder)

        conversacion = await self._obtener_conversacion_o_404(conversacion_public_id)
        conversacion.estado = estado
        conversacion = await self.conversacion_repository.update(conversacion)
        await self.session.commit()
        contactos, usuarios = await self._resolver_contexto([conversacion])
        return self._a_conversacion_respuesta(conversacion, contactos, usuarios)

    async def marcar_leido(
        self, sesion: SesionUsuario, conversacion_public_id: UUID
    ) -> ConversacionRespuesta:
        """Marcar la conversación como leída: `no_leidos` a 0. El GET de
        detalle no tiene este efecto (una lectura no marca): el frontend
        llama aquí cuando el agente abre el hilo."""
        _exigir_permiso(sesion, Permiso.inbox_responder)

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

    async def listar_embudos(self, sesion: SesionUsuario) -> list[EmbudoRespuesta]:
        _exigir_permiso(sesion, Permiso.pipeline_ver)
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
        self,
        sesion: SesionUsuario,
        embudo_public_id: UUID,
        pagina: int,
        por_pagina: int,
        busqueda: str | None = None,
        etapa_public_id: UUID | None = None,
        asignado: bool | None = None,
        asignado_usuario_public_id: UUID | None = None,
        orden: OrdenOportunidad = OrdenOportunidad.actualizado_desc,
    ) -> OportunidadesPaginadasRespuesta:
        """Tablero de oportunidades de un embudo, con filtros y orden.
        `busqueda` casa con el nombre o con el teléfono del contacto
        (resuelto vía `ContactsService`). El conteo y los totales por
        etapa usan el mismo filtro que el listado, para que columnas y
        tarjetas coincidan."""
        _exigir_permiso(sesion, Permiso.pipeline_ver)

        embudo = await self._obtener_embudo_o_404(embudo_public_id)
        filtros = FiltrosOportunidad(
            busqueda=busqueda.strip() if busqueda else None,
            asignado=asignado,
            orden=orden,
        )
        if filtros.busqueda:
            filtros.contacto_ids = await self._resolver_contacto_ids_por_telefono(
                filtros.busqueda
            )
        if etapa_public_id is not None:
            etapa = await self._obtener_etapa_o_404(etapa_public_id)
            filtros.etapa_id = etapa.id
        if asignado_usuario_public_id is not None:
            filtros.asignado_usuario_id = await self._resolver_asignado(
                asignado_usuario_public_id
            )
        total = await self.oportunidad_repository.contar_por_embudo(embudo.id, filtros)
        oportunidades = await self.oportunidad_repository.listar_por_embudo(
            embudo.id, por_pagina, (pagina - 1) * por_pagina, filtros
        )
        etapas = await self.etapa_embudo_repository.listar_por_embudo(embudo.id)
        etapas_por_id = {etapa.id: etapa for etapa in etapas}
        totales = await self.oportunidad_repository.totales_por_etapa(
            embudo.id, filtros
        )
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

    async def obtener_oportunidad(
        self, sesion: SesionUsuario, oportunidad_public_id: UUID
    ) -> OportunidadRespuesta:
        _exigir_permiso(sesion, Permiso.pipeline_ver)
        oportunidad = await self._obtener_oportunidad_o_404(oportunidad_public_id)
        return await self._a_oportunidad_respuesta_de(oportunidad)

    async def crear_oportunidad(
        self, sesion: SesionUsuario, datos: CrearOportunidadRequest
    ) -> OportunidadRespuesta:
        """Crear una oportunidad. Sin etapa cae en la primera del embudo
        por posición; sin nombre usa el teléfono del contacto; el
        `estado` se deriva de la etapa destino."""
        _exigir_permiso(sesion, Permiso.pipeline_editar)

        contacto = await self.contacts_service.obtener_contacto(
            datos.contacto_public_id
        )
        embudo = await self._obtener_embudo_o_404(datos.embudo_public_id)
        if datos.etapa_public_id is not None:
            etapa = await self.etapa_embudo_repository.obtener_por_public_id(
                datos.etapa_public_id
            )
            if etapa is None or etapa.embudo_id != embudo.id:
                raise EtapaEmbudoNoEncontradaError(
                    "La etapa no existe o no pertenece a este embudo."
                )
        else:
            etapa = await self.etapa_embudo_repository.obtener_primera_por_embudo(
                embudo.id
            )
            if etapa is None:
                raise EtapaEmbudoNoEncontradaError("El embudo no tiene etapas todavía.")
        oportunidad = await self.oportunidad_repository.add(
            Oportunidad(
                tenant_id=get_current_tenant_id(),
                embudo_id=embudo.id,
                etapa_id=etapa.id,
                contacto_id=contacto.id,
                nombre=datos.nombre or contacto.telefono,
                valor=datos.valor,
                moneda=datos.moneda,
                probabilidad=datos.probabilidad,
                fecha_cierre_esperada=datos.fecha_cierre_esperada,
                proximo_paso=datos.proximo_paso,
                estado=self._estado_desde_etapa(etapa),
                asignado_usuario_id=await self._resolver_asignado(
                    datos.asignado_usuario_public_id
                ),
            )
        )
        await self.session.commit()
        return await self._a_oportunidad_respuesta_de(oportunidad)

    async def actualizar_oportunidad(
        self,
        sesion: SesionUsuario,
        oportunidad_public_id: UUID,
        datos: ActualizarOportunidadRequest,
    ) -> OportunidadRespuesta:
        """Actualizar una oportunidad. Solo se tocan los campos que trae
        la petición (`model_fields_set`): los nulos explícitos de
        `fecha_cierre_esperada`, `proximo_paso` y
        `asignado_usuario_public_id` limpian el valor. Con
        `etapa_public_id` cambia también de embudo y su `estado` se
        deriva de la etapa, igual que al moverla."""
        _exigir_permiso(sesion, Permiso.pipeline_editar)

        oportunidad = await self._obtener_oportunidad_o_404(oportunidad_public_id)
        campos = datos.model_fields_set
        if "nombre" in campos and datos.nombre is not None:
            oportunidad.nombre = datos.nombre
        if "valor" in campos and datos.valor is not None:
            oportunidad.valor = datos.valor
        if "probabilidad" in campos and datos.probabilidad is not None:
            oportunidad.probabilidad = datos.probabilidad
        if "fecha_cierre_esperada" in campos:
            oportunidad.fecha_cierre_esperada = datos.fecha_cierre_esperada
        if "proximo_paso" in campos:
            oportunidad.proximo_paso = datos.proximo_paso
        if "asignado_usuario_public_id" in campos:
            oportunidad.asignado_usuario_id = await self._resolver_asignado(
                datos.asignado_usuario_public_id
            )
        if "etapa_public_id" in campos and datos.etapa_public_id is not None:
            etapa = await self.etapa_embudo_repository.obtener_por_public_id(
                datos.etapa_public_id
            )
            if etapa is None:
                raise EtapaEmbudoNoEncontradaError(
                    "La etapa no existe o no pertenece a esta organización."
                )
            oportunidad.etapa_id = etapa.id
            oportunidad.embudo_id = etapa.embudo_id
            oportunidad.estado = self._estado_desde_etapa(etapa)
        oportunidad = await self.oportunidad_repository.update(oportunidad)
        await self.session.commit()
        return await self._a_oportunidad_respuesta_de(oportunidad)

    async def crear_embudo(
        self, sesion: SesionUsuario, datos: CrearEmbudoRequest
    ) -> EmbudoRespuesta:
        """Crear un embudo con sus 6 etapas por defecto. Si es el primer
        embudo del tenant queda predeterminado aunque no se pida; si se
        pide predeterminado, se lo quita a los demás."""
        _exigir_permiso(sesion, Permiso.pipeline_editar)

        tenant_id = get_current_tenant_id()
        es_predeterminado = datos.es_predeterminado
        if es_predeterminado:
            await self._quitar_predeterminado()
        elif await self.embudo_repository.contar() == 0:
            es_predeterminado = True
        embudo = await self.embudo_repository.add(
            Embudo(
                tenant_id=tenant_id,
                nombre=datos.nombre,
                es_predeterminado=es_predeterminado,
            )
        )
        etapas = [
            await self.etapa_embudo_repository.add(
                EtapaEmbudo(
                    tenant_id=tenant_id,
                    embudo_id=embudo.id,
                    nombre=nombre,
                    posicion=posicion,
                    color=None,
                    es_ganada=es_ganada,
                    es_perdida=es_perdida,
                )
            )
            for posicion, (nombre, es_ganada, es_perdida) in enumerate(
                _ETAPAS_POR_DEFECTO
            )
        ]
        await self.session.commit()
        return EmbudoRespuesta(
            public_id=embudo.public_id,
            nombre=embudo.nombre,
            es_predeterminado=embudo.es_predeterminado,
            etapas=[self._a_etapa_respuesta(etapa) for etapa in etapas],
            creado_en=embudo.creado_en,
        )

    async def crear_etapa(
        self,
        sesion: SesionUsuario,
        embudo_public_id: UUID,
        datos: CrearEtapaEmbudoRequest,
    ) -> EtapaEmbudoRespuesta:
        """Crear una etapa al final del embudo. Si se marca ganada (o
        perdida), se lo quita a las demás etapas del embudo: solo hay una
        de cada."""
        _exigir_permiso(sesion, Permiso.pipeline_editar)

        embudo = await self._obtener_embudo_o_404(embudo_public_id)
        if datos.es_ganada:
            await self._quitar_terminal(embudo.id, "es_ganada")
        if datos.es_perdida:
            await self._quitar_terminal(embudo.id, "es_perdida")
        max_posicion = await self.etapa_embudo_repository.obtener_max_posicion(
            embudo.id
        )
        etapa = await self.etapa_embudo_repository.add(
            EtapaEmbudo(
                tenant_id=get_current_tenant_id(),
                embudo_id=embudo.id,
                nombre=datos.nombre,
                posicion=max_posicion + 1 if max_posicion is not None else 0,
                color=datos.color,
                es_ganada=datos.es_ganada,
                es_perdida=datos.es_perdida,
            )
        )
        await self.session.commit()
        return self._a_etapa_respuesta(etapa)

    async def actualizar_etapa(
        self,
        sesion: SesionUsuario,
        etapa_public_id: UUID,
        datos: ActualizarEtapaEmbudoRequest,
    ) -> EtapaEmbudoRespuesta:
        """Actualizar una etapa. Solo se tocan los campos que trae la
        petición; un `color` nulo explícito lo limpia. Marcar ganada (o
        perdida) se lo quita a las demás etapas del embudo y desmarca la
        terminal contraria de esta misma etapa."""
        _exigir_permiso(sesion, Permiso.pipeline_editar)

        etapa = await self._obtener_etapa_o_404(etapa_public_id)
        campos = datos.model_fields_set
        if "nombre" in campos and datos.nombre is not None:
            etapa.nombre = datos.nombre
        if "color" in campos:
            etapa.color = datos.color
        if "es_ganada" in campos and datos.es_ganada is not None:
            if datos.es_ganada:
                await self._quitar_terminal(etapa.embudo_id, "es_ganada")
                etapa.es_perdida = False
            etapa.es_ganada = datos.es_ganada
        if "es_perdida" in campos and datos.es_perdida is not None:
            if datos.es_perdida:
                await self._quitar_terminal(etapa.embudo_id, "es_perdida")
                etapa.es_ganada = False
            etapa.es_perdida = datos.es_perdida
        etapa = await self.etapa_embudo_repository.update(etapa)
        await self.session.commit()
        return self._a_etapa_respuesta(etapa)

    async def reordenar_etapas(
        self,
        sesion: SesionUsuario,
        embudo_public_id: UUID,
        datos: ReordenarEtapasRequest,
    ) -> list[EtapaEmbudoRespuesta]:
        """Reordenar las etapas de un embudo. La lista debe coincidir
        exactamente con sus etapas. Dos pasadas para no violar la unique
        `(embudo_id, posicion)` a mitad del reorden: primero todas a un
        desplazamiento temporal y luego al orden final."""
        _exigir_permiso(sesion, Permiso.pipeline_editar)

        embudo = await self._obtener_embudo_o_404(embudo_public_id)
        etapas = await self.etapa_embudo_repository.listar_por_embudo(embudo.id)
        if {etapa.public_id for etapa in etapas} != set(datos.etapa_public_ids) or len(
            set(datos.etapa_public_ids)
        ) != len(datos.etapa_public_ids):
            raise EtapasNoCoincidenError(
                "El nuevo orden debe incluir todas las etapas del embudo, "
                "sin faltar, sobrar ni repetir."
            )
        por_public_id = {etapa.public_id: etapa for etapa in etapas}
        desplazamiento = len(etapas)
        for etapa in etapas:
            etapa.posicion += desplazamiento
            await self.etapa_embudo_repository.update(etapa)
        for posicion, public_id in enumerate(datos.etapa_public_ids):
            etapa = por_public_id[public_id]
            etapa.posicion = posicion
            await self.etapa_embudo_repository.update(etapa)
        await self.session.commit()
        return [
            self._a_etapa_respuesta(por_public_id[public_id])
            for public_id in datos.etapa_public_ids
        ]

    async def eliminar_etapa(
        self, sesion: SesionUsuario, etapa_public_id: UUID
    ) -> None:
        """Eliminar una etapa vacía. Con oportunidades, o siendo la última
        del embudo, no se puede eliminar (409)."""
        _exigir_permiso(sesion, Permiso.pipeline_editar)

        etapa = await self._obtener_etapa_o_404(etapa_public_id)
        if await self.oportunidad_repository.contar_por_etapa(etapa.id) > 0:
            raise EliminarEtapaNoPermitidaError(
                "Esta etapa tiene oportunidades: mueve las oportunidades "
                "antes de eliminarla."
            )
        etapas = await self.etapa_embudo_repository.listar_por_embudo(etapa.embudo_id)
        if len(etapas) <= 1:
            raise EliminarEtapaNoPermitidaError(
                "No se puede eliminar la última etapa del embudo."
            )
        await self.etapa_embudo_repository.delete(etapa)
        await self.session.commit()

    async def listar_notas_contacto(
        self,
        sesion: SesionUsuario,
        contacto_public_id: UUID,
        pagina: int,
        por_pagina: int,
    ) -> NotasContactoPaginadasRespuesta:
        _exigir_permiso(sesion, Permiso.inbox_ver)
        contacto = await self.contacts_service.obtener_contacto(contacto_public_id)
        total = await self.nota_contacto_repository.contar_por_contacto(contacto.id)
        notas = await self.nota_contacto_repository.listar_por_contacto(
            contacto.id, por_pagina, (pagina - 1) * por_pagina
        )
        autores = await self._resolver_usuarios(
            [nota.usuario_id for nota in notas if nota.usuario_id is not None]
        )
        return NotasContactoPaginadasRespuesta(
            notas=[
                NotaContactoRespuesta(
                    public_id=nota.public_id,
                    cuerpo=nota.cuerpo,
                    autor_public_id=(
                        autores.get(nota.usuario_id)
                        if nota.usuario_id is not None
                        else None
                    ),
                    creado_en=nota.creado_en,
                    actualizado_en=nota.actualizado_en,
                )
                for nota in notas
            ],
            total=total,
            pagina=pagina,
            por_pagina=por_pagina,
        )

    async def crear_nota_contacto(
        self,
        sesion: SesionUsuario,
        contacto_public_id: UUID,
        cuerpo: str,
        autor_usuario_id: int,
    ) -> NotaContactoRespuesta:
        """Nota libre sobre un contacto, con el usuario de la sesión como
        autor."""
        _exigir_permiso(sesion, Permiso.inbox_responder)

        contacto = await self.contacts_service.obtener_contacto(contacto_public_id)
        nota = await self.nota_contacto_repository.add(
            NotaContacto(
                tenant_id=get_current_tenant_id(),
                contacto_id=contacto.id,
                usuario_id=autor_usuario_id,
                cuerpo=cuerpo,
            )
        )
        await self.session.commit()
        autores = await self._resolver_usuarios([autor_usuario_id])
        return NotaContactoRespuesta(
            public_id=nota.public_id,
            cuerpo=nota.cuerpo,
            autor_public_id=autores.get(autor_usuario_id),
            creado_en=nota.creado_en,
            actualizado_en=nota.actualizado_en,
        )

    async def actualizar_nota_contacto(
        self,
        sesion: SesionUsuario,
        contacto_public_id: UUID,
        nota_public_id: UUID,
        cuerpo: str,
    ) -> NotaContactoRespuesta:
        """Actualizar el cuerpo de una nota. La nota debe ser del
        contacto: una nota de otro contacto (o de otro tenant) es 404.
        El autor no cambia: sigue siendo quien la escribió."""
        _exigir_permiso(sesion, Permiso.inbox_responder)

        contacto = await self.contacts_service.obtener_contacto(contacto_public_id)
        nota = await self._obtener_nota_o_404(contacto.id, nota_public_id)
        nota.cuerpo = cuerpo
        nota = await self.nota_contacto_repository.update(nota)
        await self.session.commit()
        autores = await self._resolver_usuarios(
            [nota.usuario_id] if nota.usuario_id is not None else []
        )
        return NotaContactoRespuesta(
            public_id=nota.public_id,
            cuerpo=nota.cuerpo,
            autor_public_id=(
                autores.get(nota.usuario_id) if nota.usuario_id is not None else None
            ),
            creado_en=nota.creado_en,
            actualizado_en=nota.actualizado_en,
        )

    async def eliminar_nota_contacto(
        self, sesion: SesionUsuario, contacto_public_id: UUID, nota_public_id: UUID
    ) -> None:
        """Eliminar una nota. La nota debe ser del contacto: una nota de
        otro contacto (o de otro tenant) es 404."""
        _exigir_permiso(sesion, Permiso.inbox_responder)

        contacto = await self.contacts_service.obtener_contacto(contacto_public_id)
        nota = await self._obtener_nota_o_404(contacto.id, nota_public_id)
        await self.nota_contacto_repository.delete(nota)
        await self.session.commit()

    async def obtener_historial_contacto(
        self,
        sesion: SesionUsuario,
        contacto_public_id: UUID,
        pagina: int,
        por_pagina: int,
    ) -> HistorialContactoPaginadoRespuesta:
        """Línea de tiempo 360° del contacto, la más reciente primero:
        mensajes de todas sus conversaciones, notas y oportunidades
        (estas últimas como eventos derivados por creación/actualización,
        sin tabla de movimientos). 404 si el contacto no es del tenant."""
        _exigir_permiso(sesion, Permiso.inbox_ver)

        contacto = await self.contacts_service.obtener_contacto(contacto_public_id)
        total = await self.historial_contacto_repository.contar_por_contacto(
            contacto.id
        )
        eventos = await self.historial_contacto_repository.listar_por_contacto(
            contacto.id, por_pagina, (pagina - 1) * por_pagina
        )
        autores = await self._resolver_usuarios(
            [
                evento.autor_usuario_id
                for evento in eventos
                if evento.autor_usuario_id is not None
            ]
        )
        return HistorialContactoPaginadoRespuesta(
            contacto=ContactoResumen(
                public_id=contacto.public_id,
                telefono=contacto.telefono,
                variables=contacto.variables,
            ),
            eventos=[
                self._a_evento_historial_respuesta(evento, autores)
                for evento in eventos
            ],
            total=total,
            pagina=pagina,
            por_pagina=por_pagina,
        )

    @staticmethod
    def _a_evento_historial_respuesta(
        evento: EventoHistorial, autores: dict[int, UUID]
    ) -> EventoHistorialRespuesta:
        return EventoHistorialRespuesta(
            tipo=evento.tipo,
            public_id=evento.public_id,
            creado_en=evento.creado_en,
            direccion=evento.direccion,
            canal=evento.canal,
            cuerpo=evento.cuerpo,
            estado_mensaje=evento.estado_mensaje,
            conversacion_public_id=evento.conversacion_public_id,
            autor_public_id=(
                autores.get(evento.autor_usuario_id)
                if evento.autor_usuario_id is not None
                else None
            ),
            nota_actualizado_en=evento.nota_actualizado_en,
            oportunidad_nombre=evento.oportunidad_nombre,
            oportunidad_valor=evento.oportunidad_valor,
            oportunidad_moneda=evento.oportunidad_moneda,
            oportunidad_estado=evento.oportunidad_estado,
            etapa_nombre=evento.etapa_nombre,
            embudo_nombre=evento.embudo_nombre,
            embudo_public_id=evento.embudo_public_id,
            es_creacion=evento.es_creacion,
            oportunidad_creado_en=evento.oportunidad_creado_en,
        )

    async def _obtener_nota_o_404(
        self, contacto_id: int, nota_public_id: UUID
    ) -> NotaContacto:
        nota = await self.nota_contacto_repository.obtener_por_public_id(nota_public_id)
        if nota is None or nota.contacto_id != contacto_id:
            raise NotaContactoNoEncontradaError(
                "La nota no existe o no pertenece a este contacto."
            )
        return nota

    async def obtener_conversacion_de_contacto(
        self, sesion: SesionUsuario, contacto_public_id: UUID
    ) -> ConversacionRespuesta:
        """La conversación más reciente de un contacto, cualquier canal.
        404 si el contacto no tiene conversaciones."""
        _exigir_permiso(sesion, Permiso.inbox_ver)

        contacto = await self.contacts_service.obtener_contacto(contacto_public_id)
        conversacion = (
            await self.conversacion_repository.obtener_mas_reciente_por_contacto(
                contacto.id
            )
        )
        if conversacion is None:
            raise ConversacionNoEncontradaError(
                "Este contacto no tiene conversaciones todavía."
            )
        contactos, usuarios = await self._resolver_contexto([conversacion])
        return self._a_conversacion_respuesta(conversacion, contactos, usuarios)

    async def mover_etapa(
        self, sesion: SesionUsuario, oportunidad_public_id: UUID, etapa_public_id: UUID
    ) -> OportunidadRespuesta:
        """Mover la oportunidad a otra etapa, del mismo embudo o de otro
        embudo del tenant. Al cambiar de embudo se actualizan `etapa_id`
        y `embudo_id` (al embudo de la etapa destino); el `estado` se
        deriva de la etapa destino (ganada/perdida si es terminal,
        abierta si no)."""
        _exigir_permiso(sesion, Permiso.oportunidad_mover)

        oportunidad = await self._obtener_oportunidad_o_404(oportunidad_public_id)
        etapa = await self._obtener_etapa_o_404(etapa_public_id)
        oportunidad.etapa_id = etapa.id
        oportunidad.embudo_id = etapa.embudo_id
        oportunidad.estado = self._estado_desde_etapa(etapa)
        oportunidad = await self.oportunidad_repository.update(oportunidad)
        await self.session.commit()
        return await self._a_oportunidad_respuesta_de(oportunidad)

    async def _obtener_embudo_o_404(self, embudo_public_id: UUID) -> Embudo:
        embudo = await self.embudo_repository.obtener_por_public_id(embudo_public_id)
        if embudo is None:
            raise EmbudoNoEncontradoError(
                "El embudo no existe o no pertenece a esta organización."
            )
        return embudo

    async def _obtener_etapa_o_404(self, etapa_public_id: UUID) -> EtapaEmbudo:
        etapa = await self.etapa_embudo_repository.obtener_por_public_id(
            etapa_public_id
        )
        if etapa is None:
            raise EtapaEmbudoNoEncontradaError(
                "La etapa no existe o no pertenece a esta organización."
            )
        return etapa

    async def _obtener_oportunidad_o_404(
        self, oportunidad_public_id: UUID
    ) -> Oportunidad:
        oportunidad = await self.oportunidad_repository.obtener_por_public_id(
            oportunidad_public_id
        )
        if oportunidad is None:
            raise OportunidadNoEncontradaError(
                "La oportunidad no existe o no pertenece a esta organización."
            )
        return oportunidad

    @staticmethod
    def _estado_desde_etapa(etapa: EtapaEmbudo) -> EstadoOportunidad:
        if etapa.es_ganada:
            return EstadoOportunidad.ganada
        if etapa.es_perdida:
            return EstadoOportunidad.perdida
        return EstadoOportunidad.abierta

    async def _resolver_asignado(
        self, asignado_usuario_public_id: UUID | None
    ) -> int | None:
        """Id interno del usuario asignado (`None` deja sin asignar). El
        usuario debe existir y pertenecer al tenant."""
        if asignado_usuario_public_id is None:
            return None
        usuario = await self.auth_service.obtener_usuario_por_public_id(
            asignado_usuario_public_id
        )
        if usuario is None:
            raise UsuarioNoEncontradoError(
                "El usuario no existe o no pertenece a esta organización."
            )
        return usuario.id

    async def _quitar_predeterminado(self) -> None:
        for embudo in await self.embudo_repository.listar():
            if embudo.es_predeterminado:
                embudo.es_predeterminado = False
                await self.embudo_repository.update(embudo)

    async def _quitar_terminal(self, embudo_id: int, campo: str) -> None:
        """Quita la marca terminal (`es_ganada` o `es_perdida`) de las
        etapas del embudo: solo puede haber una ganada y una perdida."""
        for etapa in await self.etapa_embudo_repository.listar_por_embudo(embudo_id):
            if getattr(etapa, campo):
                setattr(etapa, campo, False)
                await self.etapa_embudo_repository.update(etapa)

    async def _resolver_contacto_ids_por_telefono(self, texto: str) -> list[int]:
        """Contactos cuyo teléfono casa con el texto (ILIKE). Se pagina
        hasta agotar el total para no perder contactos si hay más de una
        página."""
        ids: list[int] = []
        pagina = 1
        while True:
            contactos, total = await self.contacts_service.listar_contactos(
                pagina, _PAGINA_CONTACTOS_BUSQUEDA, texto
            )
            ids.extend(contacto.id for contacto in contactos)
            if len(ids) >= total or not contactos:
                break
            pagina += 1
        return ids

    async def _a_oportunidad_respuesta_de(
        self, oportunidad: Oportunidad
    ) -> OportunidadRespuesta:
        embudo = await self.embudo_repository.get_by_id(oportunidad.embudo_id)
        if embudo is None:  # No debería pasar: la FK con CASCADE lo garantiza.
            raise EmbudoNoEncontradoError(
                "El embudo no existe o no pertenece a esta organización."
            )
        etapas = await self.etapa_embudo_repository.listar_por_embudo(embudo.id)
        etapas_por_id = {etapa.id: etapa for etapa in etapas}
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
                    public_id=contacto.public_id,
                    telefono=contacto.telefono,
                    variables=contacto.variables,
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
                    public_id=contacto.public_id,
                    telefono=contacto.telefono,
                    variables=contacto.variables,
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
