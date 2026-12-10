"""Lectura y escritura del CRM: bandeja de entrada, embudos y oportunidades.

Cada endpoint exige su permiso del catálogo de auth (el service lo
chequea con la sesión; sin él la API responde 403): lectura de
bandeja, notas e historial con `inbox.ver`; responder, asignar,
cambiar estado, marcar leído y escribir notas con `inbox.responder`;
lectura de embudos y oportunidades con `pipeline.ver`; crear/editar
embudos, etapas y oportunidades con `pipeline.editar`; mover
oportunidades entre etapas con `oportunidad.mover`.

Lectura: listar conversaciones (con paginación y filtro por estado/
asignado), detalle de una conversación con sus mensajes, embudos con
sus etapas, y oportunidades de un embudo con totales por etapa (con
filtros por texto, etapa y asignado, y orden). También la conversación
más reciente de un contacto y sus notas.
Escritura de bandeja: responder (texto libre dentro de la ventana de
24 h de WhatsApp, plantilla aprobada fuera de ella), asignar a un
agente, cerrar/reabrir y marcar como leída.
Escritura de oportunidades: crear y actualizar oportunidades, crear
embudos (con sus 6 etapas por defecto) y etapas, actualizar y
reordenar etapas, eliminar etapas vacías, y crear, actualizar y
eliminar notas de contacto.
Lectura de historial: línea de tiempo 360° de un contacto (mensajes de
todas sus conversaciones, notas y oportunidades como eventos
derivados), la más reciente primero.
"""

from typing import Annotated
from uuid import UUID

import httpx
from fastapi import APIRouter, HTTPException, Query, Response, status

from app.auth.dependencies import SesionActual
from app.contacts.exceptions import ContactoNoEncontradoError
from app.crm.dependencies import CrmServiceDep
from app.crm.enums.crm_enums import EstadoConversacion, OrdenOportunidad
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
from app.crm.schemas.crm_schema import (
    ActualizarEtapaEmbudoRequest,
    ActualizarNotaContactoRequest,
    ActualizarOportunidadRequest,
    AsignarConversacionRequest,
    CambiarEstadoConversacionRequest,
    ConversacionDetalleRespuesta,
    ConversacionesPaginadasRespuesta,
    ConversacionRespuesta,
    CrearEmbudoRequest,
    CrearEtapaEmbudoRequest,
    CrearNotaContactoRequest,
    CrearOportunidadRequest,
    EmbudoRespuesta,
    EtapaEmbudoRespuesta,
    HistorialContactoPaginadoRespuesta,
    MensajeRespuesta,
    MoverEtapaOportunidadRequest,
    NotaContactoRespuesta,
    NotasContactoPaginadasRespuesta,
    OportunidadesPaginadasRespuesta,
    OportunidadRespuesta,
    ReordenarEtapasRequest,
    ResponderConversacionRequest,
)
from app.messaging.exceptions import (
    ConexionWhatsappNoEncontradaError,
    VariableFaltanteParaEnvioError,
)
from app.messaging.services.dispatcher_service import CanalSinProveedorError
from app.templates.exceptions import (
    ContactoNoEncontradoParaRenderizarError,
    PlantillaNoEncontradaError,
    VariableFaltanteEnRenderizadoError,
)

router = APIRouter(prefix="/crm", tags=["crm"])


@router.get(
    "/conversaciones",
    response_model=ConversacionesPaginadasRespuesta,
)
async def listar_conversaciones(
    sesion: SesionActual,
    service: CrmServiceDep,
    # Annotated (no `= Query(...)`): ruff B008 no reconoce un Enum como
    # tipo válido de query string y marca el `Query` en el default.
    estado: Annotated[EstadoConversacion | None, Query(default=None)] = None,
    asignado: bool | None = Query(
        default=None,
        description="true: solo con asignado; false: solo sin asignar",
    ),
    pagina: int = Query(default=1, ge=1),
    por_pagina: int = Query(default=20, ge=1, le=200),
) -> ConversacionesPaginadasRespuesta:
    return await service.listar_conversaciones(
        sesion, pagina, por_pagina, estado, asignado
    )


@router.get(
    "/conversaciones/{conversacion_public_id}",
    response_model=ConversacionDetalleRespuesta,
)
async def obtener_conversacion(
    conversacion_public_id: UUID,
    sesion: SesionActual,
    service: CrmServiceDep,
    pagina: int = Query(default=1, ge=1),
    por_pagina: int = Query(default=20, ge=1, le=200),
) -> ConversacionDetalleRespuesta:
    try:
        return await service.obtener_conversacion(
            sesion, conversacion_public_id, pagina, por_pagina
        )
    except ConversacionNoEncontradaError as error:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(error)) from error


@router.get(
    "/embudos",
    response_model=list[EmbudoRespuesta],
)
async def listar_embudos(
    sesion: SesionActual,
    service: CrmServiceDep,
) -> list[EmbudoRespuesta]:
    return await service.listar_embudos(sesion)


@router.post(
    "/embudos",
    response_model=EmbudoRespuesta,
    status_code=status.HTTP_201_CREATED,
)
async def crear_embudo(
    body: CrearEmbudoRequest,
    sesion: SesionActual,
    service: CrmServiceDep,
) -> EmbudoRespuesta:
    return await service.crear_embudo(sesion, body)


@router.post(
    "/embudos/{embudo_public_id}/etapas",
    response_model=EtapaEmbudoRespuesta,
    status_code=status.HTTP_201_CREATED,
)
async def crear_etapa_embudo(
    embudo_public_id: UUID,
    body: CrearEtapaEmbudoRequest,
    sesion: SesionActual,
    service: CrmServiceDep,
) -> EtapaEmbudoRespuesta:
    try:
        return await service.crear_etapa(sesion, embudo_public_id, body)
    except EmbudoNoEncontradoError as error:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(error)) from error


@router.patch(
    "/embudos/{embudo_public_id}/etapas/reordenar",
    response_model=list[EtapaEmbudoRespuesta],
)
async def reordenar_etapas_embudo(
    embudo_public_id: UUID,
    body: ReordenarEtapasRequest,
    sesion: SesionActual,
    service: CrmServiceDep,
) -> list[EtapaEmbudoRespuesta]:
    try:
        return await service.reordenar_etapas(sesion, embudo_public_id, body)
    except EmbudoNoEncontradoError as error:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(error)) from error
    except EtapasNoCoincidenError as error:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT, str(error)
        ) from error


@router.patch(
    "/etapas/{etapa_public_id}",
    response_model=EtapaEmbudoRespuesta,
)
async def actualizar_etapa_embudo(
    etapa_public_id: UUID,
    body: ActualizarEtapaEmbudoRequest,
    sesion: SesionActual,
    service: CrmServiceDep,
) -> EtapaEmbudoRespuesta:
    try:
        return await service.actualizar_etapa(sesion, etapa_public_id, body)
    except EtapaEmbudoNoEncontradaError as error:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(error)) from error


@router.delete(
    "/etapas/{etapa_public_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def eliminar_etapa_embudo(
    etapa_public_id: UUID,
    sesion: SesionActual,
    service: CrmServiceDep,
) -> Response:
    try:
        await service.eliminar_etapa(sesion, etapa_public_id)
    except EtapaEmbudoNoEncontradaError as error:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(error)) from error
    except EliminarEtapaNoPermitidaError as error:
        raise HTTPException(status.HTTP_409_CONFLICT, str(error)) from error
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get(
    "/embudos/{embudo_public_id}/oportunidades",
    response_model=OportunidadesPaginadasRespuesta,
)
async def listar_oportunidades(
    embudo_public_id: UUID,
    sesion: SesionActual,
    service: CrmServiceDep,
    busqueda: str | None = Query(
        default=None,
        description="Casa con el nombre de la oportunidad o con el "
        "teléfono del contacto",
    ),
    # El cliente manda los query params en camelCase (misma convención
    # que los alias JSON de BaseSchema); FastAPI enlaza por nombre, así
    # que sin `alias` estos tres filtros no enlazarían y quedarían en
    # None (el filtro de etapa, el de asignado concreto y el tamaño de
    # página no harían nada).
    etapa_public_id: Annotated[
        UUID | None, Query(default=None, alias="etapaPublicId")
    ] = None,
    asignado: bool | None = Query(
        default=None,
        description="true: solo con asignado; false: solo sin asignar",
    ),
    asignado_usuario_public_id: Annotated[
        UUID | None, Query(default=None, alias="asignadoUsuarioPublicId")
    ] = None,
    # Igual que `estado` arriba: el Enum va en Annotated.
    orden: Annotated[
        OrdenOportunidad, Query(default=OrdenOportunidad.actualizado_desc)
    ] = OrdenOportunidad.actualizado_desc,
    pagina: int = Query(default=1, ge=1),
    por_pagina: int = Query(default=20, ge=1, le=200, alias="porPagina"),
) -> OportunidadesPaginadasRespuesta:
    try:
        return await service.listar_oportunidades(
            sesion,
            embudo_public_id,
            pagina,
            por_pagina,
            busqueda=busqueda,
            etapa_public_id=etapa_public_id,
            asignado=asignado,
            asignado_usuario_public_id=asignado_usuario_public_id,
            orden=orden,
        )
    except (
        EmbudoNoEncontradoError,
        EtapaEmbudoNoEncontradaError,
        UsuarioNoEncontradoError,
    ) as error:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(error)) from error


@router.get(
    "/oportunidades/{oportunidad_public_id}",
    response_model=OportunidadRespuesta,
)
async def obtener_oportunidad(
    oportunidad_public_id: UUID,
    sesion: SesionActual,
    service: CrmServiceDep,
) -> OportunidadRespuesta:
    try:
        return await service.obtener_oportunidad(sesion, oportunidad_public_id)
    except OportunidadNoEncontradaError as error:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(error)) from error


@router.post(
    "/oportunidades",
    response_model=OportunidadRespuesta,
    status_code=status.HTTP_201_CREATED,
)
async def crear_oportunidad(
    body: CrearOportunidadRequest,
    sesion: SesionActual,
    service: CrmServiceDep,
) -> OportunidadRespuesta:
    try:
        return await service.crear_oportunidad(sesion, body)
    except (
        ContactoNoEncontradoError,
        EmbudoNoEncontradoError,
        EtapaEmbudoNoEncontradaError,
        UsuarioNoEncontradoError,
    ) as error:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(error)) from error


@router.patch(
    "/oportunidades/{oportunidad_public_id}",
    response_model=OportunidadRespuesta,
)
async def actualizar_oportunidad(
    oportunidad_public_id: UUID,
    body: ActualizarOportunidadRequest,
    sesion: SesionActual,
    service: CrmServiceDep,
) -> OportunidadRespuesta:
    try:
        return await service.actualizar_oportunidad(sesion, oportunidad_public_id, body)
    except (
        OportunidadNoEncontradaError,
        EtapaEmbudoNoEncontradaError,
        UsuarioNoEncontradoError,
    ) as error:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(error)) from error


@router.get(
    "/contactos/{contacto_public_id}/notas",
    response_model=NotasContactoPaginadasRespuesta,
)
async def listar_notas_contacto(
    contacto_public_id: UUID,
    sesion: SesionActual,
    service: CrmServiceDep,
    pagina: int = Query(default=1, ge=1),
    por_pagina: int = Query(default=20, ge=1, le=200),
) -> NotasContactoPaginadasRespuesta:
    try:
        return await service.listar_notas_contacto(
            sesion, contacto_public_id, pagina, por_pagina
        )
    except ContactoNoEncontradoError as error:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(error)) from error


@router.get(
    "/contactos/{contacto_public_id}/historial",
    response_model=HistorialContactoPaginadoRespuesta,
)
async def obtener_historial_contacto(
    contacto_public_id: UUID,
    sesion: SesionActual,
    service: CrmServiceDep,
    pagina: int = Query(default=1, ge=1),
    por_pagina: int = Query(default=20, ge=1, le=200),
) -> HistorialContactoPaginadoRespuesta:
    try:
        return await service.obtener_historial_contacto(
            sesion, contacto_public_id, pagina, por_pagina
        )
    except ContactoNoEncontradoError as error:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(error)) from error


@router.post(
    "/contactos/{contacto_public_id}/notas",
    response_model=NotaContactoRespuesta,
    status_code=status.HTTP_201_CREATED,
)
async def crear_nota_contacto(
    contacto_public_id: UUID,
    body: CrearNotaContactoRequest,
    sesion: SesionActual,
    service: CrmServiceDep,
) -> NotaContactoRespuesta:
    try:
        return await service.crear_nota_contacto(
            sesion, contacto_public_id, body.cuerpo, sesion.usuario_id
        )
    except ContactoNoEncontradoError as error:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(error)) from error


@router.patch(
    "/contactos/{contacto_public_id}/notas/{nota_public_id}",
    response_model=NotaContactoRespuesta,
)
async def actualizar_nota_contacto(
    contacto_public_id: UUID,
    nota_public_id: UUID,
    body: ActualizarNotaContactoRequest,
    sesion: SesionActual,
    service: CrmServiceDep,
) -> NotaContactoRespuesta:
    try:
        return await service.actualizar_nota_contacto(
            sesion, contacto_public_id, nota_public_id, body.cuerpo
        )
    except (
        ContactoNoEncontradoError,
        NotaContactoNoEncontradaError,
    ) as error:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(error)) from error


@router.delete(
    "/contactos/{contacto_public_id}/notas/{nota_public_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def eliminar_nota_contacto(
    contacto_public_id: UUID,
    nota_public_id: UUID,
    sesion: SesionActual,
    service: CrmServiceDep,
) -> Response:
    try:
        await service.eliminar_nota_contacto(sesion, contacto_public_id, nota_public_id)
    except (
        ContactoNoEncontradoError,
        NotaContactoNoEncontradaError,
    ) as error:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(error)) from error
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get(
    "/contactos/{contacto_public_id}/conversacion",
    response_model=ConversacionRespuesta,
)
async def obtener_conversacion_de_contacto(
    contacto_public_id: UUID,
    sesion: SesionActual,
    service: CrmServiceDep,
) -> ConversacionRespuesta:
    try:
        return await service.obtener_conversacion_de_contacto(
            sesion, contacto_public_id
        )
    except (
        ContactoNoEncontradoError,
        ConversacionNoEncontradaError,
    ) as error:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(error)) from error


@router.post(
    "/conversaciones/{conversacion_public_id}/mensajes",
    response_model=MensajeRespuesta,
    status_code=status.HTTP_201_CREATED,
)
async def responder_conversacion(
    conversacion_public_id: UUID,
    body: ResponderConversacionRequest,
    sesion: SesionActual,
    service: CrmServiceDep,
) -> MensajeRespuesta:
    try:
        return await service.responder(
            sesion, conversacion_public_id, body.cuerpo, body.plantilla_public_id
        )
    except ConversacionNoEncontradaError as error:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(error)) from error
    except (
        PlantillaNoEncontradaError,
        ContactoNoEncontradoError,
        ContactoNoEncontradoParaRenderizarError,
    ) as error:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(error)) from error
    except (
        RespuestaSinContenidoError,
        FueraDeVentanaError,
        PlantillaCanalNoCoincideError,
        TextoLibreNoSoportadoError,
        VariableFaltanteParaEnvioError,
        VariableFaltanteEnRenderizadoError,
    ) as error:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT, str(error)
        ) from error
    except (
        ConexionWhatsappNoEncontradaError,
        CanalSinProveedorError,
    ) as error:
        raise HTTPException(status.HTTP_409_CONFLICT, str(error)) from error
    except httpx.HTTPStatusError as error:
        raise HTTPException(
            status.HTTP_502_BAD_GATEWAY, "El proveedor rechazó el envío."
        ) from error


@router.patch(
    "/conversaciones/{conversacion_public_id}/asignar",
    response_model=ConversacionRespuesta,
)
async def asignar_conversacion(
    conversacion_public_id: UUID,
    body: AsignarConversacionRequest,
    sesion: SesionActual,
    service: CrmServiceDep,
) -> ConversacionRespuesta:
    try:
        return await service.asignar(
            sesion, conversacion_public_id, body.asignado_usuario_public_id
        )
    except ConversacionNoEncontradaError as error:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(error)) from error
    except UsuarioNoEncontradoError as error:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(error)) from error


@router.patch(
    "/conversaciones/{conversacion_public_id}/estado",
    response_model=ConversacionRespuesta,
)
async def cambiar_estado_conversacion(
    conversacion_public_id: UUID,
    body: CambiarEstadoConversacionRequest,
    sesion: SesionActual,
    service: CrmServiceDep,
) -> ConversacionRespuesta:
    try:
        return await service.cambiar_estado(sesion, conversacion_public_id, body.estado)
    except ConversacionNoEncontradaError as error:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(error)) from error


@router.patch(
    "/conversaciones/{conversacion_public_id}/leido",
    response_model=ConversacionRespuesta,
)
async def marcar_conversacion_leida(
    conversacion_public_id: UUID,
    sesion: SesionActual,
    service: CrmServiceDep,
) -> ConversacionRespuesta:
    try:
        return await service.marcar_leido(sesion, conversacion_public_id)
    except ConversacionNoEncontradaError as error:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(error)) from error


@router.patch(
    "/oportunidades/{oportunidad_public_id}/etapa",
    response_model=OportunidadRespuesta,
)
async def mover_oportunidad_etapa(
    oportunidad_public_id: UUID,
    body: MoverEtapaOportunidadRequest,
    sesion: SesionActual,
    service: CrmServiceDep,
) -> OportunidadRespuesta:
    try:
        return await service.mover_etapa(
            sesion, oportunidad_public_id, body.etapa_public_id
        )
    except (
        OportunidadNoEncontradaError,
        EtapaEmbudoNoEncontradaError,
        EmbudoNoEncontradoError,
    ) as error:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(error)) from error
