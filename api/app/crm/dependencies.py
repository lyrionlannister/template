"""Cableado de inyección del dominio crm."""

from typing import Annotated

from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.dependencies import get_auth_service
from app.auth.services.auth_service import AuthService
from app.contacts.dependencies import get_contacts_service
from app.contacts.services.contacts_service import ContactsService
from app.core.database.session import get_db_session
from app.crm.repositories.conversacion_repository import ConversacionRepository
from app.crm.repositories.embudo_repository import EmbudoRepository
from app.crm.repositories.etapa_embudo_repository import EtapaEmbudoRepository
from app.crm.repositories.historial_contacto_repository import (
    HistorialContactoRepository,
)
from app.crm.repositories.mensaje_repository import MensajeRepository
from app.crm.repositories.nota_contacto_repository import NotaContactoRepository
from app.crm.repositories.oportunidad_repository import OportunidadRepository
from app.crm.services.crm_service import CrmService
from app.messaging.dependencies import get_envio_mensaje_service
from app.messaging.services.envio_mensaje_service import EnvioMensajeService
from app.templates.dependencies import get_templates_service
from app.templates.services.templates_service import TemplatesService


def get_crm_service(
    session: Annotated[AsyncSession, Depends(get_db_session)],
    auth_service: Annotated[AuthService, Depends(get_auth_service)],
    contacts_service: Annotated[ContactsService, Depends(get_contacts_service)],
    envio_service: Annotated[EnvioMensajeService, Depends(get_envio_mensaje_service)],
    templates_service: Annotated[TemplatesService, Depends(get_templates_service)],
) -> CrmService:
    return CrmService(
        session,
        auth_service,
        contacts_service,
        envio_service,
        templates_service,
        ConversacionRepository(session),
        MensajeRepository(session),
        NotaContactoRepository(session),
        HistorialContactoRepository(session),
        EmbudoRepository(session),
        EtapaEmbudoRepository(session),
        OportunidadRepository(session),
    )


CrmServiceDep = Annotated[CrmService, Depends(get_crm_service)]
