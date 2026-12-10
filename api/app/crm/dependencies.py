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
from app.crm.repositories.mensaje_repository import MensajeRepository
from app.crm.repositories.nota_contacto_repository import NotaContactoRepository
from app.crm.repositories.oportunidad_repository import OportunidadRepository
from app.crm.services.crm_service import CrmService


def get_crm_service(
    session: Annotated[AsyncSession, Depends(get_db_session)],
    auth_service: Annotated[AuthService, Depends(get_auth_service)],
    contacts_service: Annotated[ContactsService, Depends(get_contacts_service)],
) -> CrmService:
    return CrmService(
        auth_service,
        contacts_service,
        ConversacionRepository(session),
        MensajeRepository(session),
        NotaContactoRepository(session),
        EmbudoRepository(session),
        EtapaEmbudoRepository(session),
        OportunidadRepository(session),
    )


CrmServiceDep = Annotated[CrmService, Depends(get_crm_service)]
