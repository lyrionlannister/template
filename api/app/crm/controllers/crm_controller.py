"""Lectura del CRM: bandeja de entrada, embudos y oportunidades.

Solo lectura en este incremento: listar conversaciones (con paginación
y filtro por estado/asignado), detalle de una conversación con sus
mensajes, embudos con sus etapas, y oportunidades de un embudo con
totales por etapa.
"""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, HTTPException, Query, status

from app.auth.dependencies import SesionActual
from app.crm.dependencies import CrmServiceDep
from app.crm.enums.crm_enums import EstadoConversacion
from app.crm.exceptions import (
    ConversacionNoEncontradaError,
    EmbudoNoEncontradoError,
)
from app.crm.schemas.crm_schema import (
    ConversacionDetalleRespuesta,
    ConversacionesPaginadasRespuesta,
    EmbudoRespuesta,
    OportunidadesPaginadasRespuesta,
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
