"""Lectura y escritura del CRM: bandeja de entrada, embudos y oportunidades.

Lectura: listar conversaciones (con paginación y filtro por estado/
asignado), detalle de una conversación con sus mensajes, embudos con
sus etapas, y oportunidades de un embudo con totales por etapa.
Escritura de bandeja: responder (texto libre dentro de la ventana de
24 h de WhatsApp, plantilla aprobada fuera de ella), asignar a un
agente, cerrar/reabrir y marcar como leída.
"""

from typing import Annotated
from uuid import UUID

import httpx
from fastapi import APIRouter, HTTPException, Query, status

from app.auth.dependencies import SesionActual
from app.contacts.exceptions import ContactoNoEncontradoError
from app.crm.dependencies import CrmServiceDep
from app.crm.enums.crm_enums import EstadoConversacion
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
from app.crm.schemas.crm_schema import (
    AsignarConversacionRequest,
    CambiarEstadoConversacionRequest,
    ConversacionDetalleRespuesta,
    ConversacionesPaginadasRespuesta,
    ConversacionRespuesta,
    EmbudoRespuesta,
    MensajeRespuesta,
    MoverEtapaOportunidadRequest,
    OportunidadesPaginadasRespuesta,
    OportunidadRespuesta,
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
    return await service.listar_conversaciones(pagina, por_pagina, estado, asignado)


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
            conversacion_public_id, pagina, por_pagina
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
    return await service.listar_embudos()


@router.get(
    "/embudos/{embudo_public_id}/oportunidades",
    response_model=OportunidadesPaginadasRespuesta,
)
async def listar_oportunidades(
    embudo_public_id: UUID,
    sesion: SesionActual,
    service: CrmServiceDep,
    pagina: int = Query(default=1, ge=1),
    por_pagina: int = Query(default=20, ge=1, le=200),
) -> OportunidadesPaginadasRespuesta:
    try:
        return await service.listar_oportunidades(embudo_public_id, pagina, por_pagina)
    except EmbudoNoEncontradoError as error:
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
            conversacion_public_id, body.cuerpo, body.plantilla_public_id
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
            conversacion_public_id, body.asignado_usuario_public_id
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
        return await service.cambiar_estado(conversacion_public_id, body.estado)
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
        return await service.marcar_leido(conversacion_public_id)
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
        return await service.mover_etapa(oportunidad_public_id, body.etapa_public_id)
    except (
        OportunidadNoEncontradaError,
        EtapaEmbudoNoEncontradaError,
        EmbudoNoEncontradoError,
    ) as error:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(error)) from error
    except EtapaNoPerteneceAlEmbudoError as error:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT, str(error)
        ) from error
