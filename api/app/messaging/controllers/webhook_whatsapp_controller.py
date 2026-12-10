"""Webhook de WhatsApp (Meta Cloud API): verificación y recepción.

Público por diseño (la verificación es la firma HMAC, no una sesión):
ningún navegador lo llama, así que no exige autenticación ni CSRF.
Distinto del webhook de billing (`/billing/webhooks/wompi`): ese es de
Wompi, este es de Meta. No confundirlos.

Dos formas de webhook, según de qué app de Meta cuelgue el número:

- URL única `/webhooks/whatsapp`: para los tenants con la app de Pulso.
  La firma se verifica con el app secret global y el desafío con el
  verify token global. El tenant se resuelve por el `phone_number_id`
  del payload.
- URL dinámica `/webhooks/whatsapp/{tenant_public_id}`: para el tenant
  con SU propia app de Meta. El tenant registra esa URL en SU app y la
  firma se verifica con SU app secret (o el global si su conexión es con
  la app de Pulso). Además se cruza que el `phone_number_id` del payload
  pertenezca a ese tenant: la URL de un tenant no sirve para inyectar
  eventos de otro.

- GET: Meta verifica la URL con `hub.mode`, `hub.verify_token` y
  `hub.challenge`. Si el modo es `subscribe` y el token coincide, se
  devuelve el challenge tal cual (texto plano); si no, 403.
- POST: Meta envía los eventos. La firma `X-Hub-Signature-256` se
  verifica con el app secret antes de parsear; firma inválida 401, JSON
  inválido 400. Un 200 no significa que cada mensaje se enrutara: los
  que no se pueden enrutar se ignoran y se registran, para no provocar
  reintentos de Meta.
"""

import hmac
from uuid import UUID

from fastapi import APIRouter, HTTPException, Query, Request, status
from fastapi.responses import PlainTextResponse

from app.core.config.settings import get_settings
from app.crm.dependencies import CrmServiceDep
from app.messaging.dependencies import RecepcionWhatsappServiceDep
from app.messaging.exceptions import (
    FirmaWebhookInvalidaError,
    PayloadWebhookInvalidoError,
    TenantWebhookNoCoincideError,
    TenantWebhookNoEncontradoError,
)

router = APIRouter(prefix="/webhooks", tags=["webhooks"])


@router.get("/whatsapp", response_class=PlainTextResponse)
async def verificar_webhook(
    hub_mode: str | None = Query(default=None, alias="hub.mode"),
    hub_verify_token: str | None = Query(default=None, alias="hub.verify_token"),
    hub_challenge: str | None = Query(default=None, alias="hub.challenge"),
) -> PlainTextResponse:
    token_esperado = get_settings().messaging.whatsapp_verify_token.get_secret_value()
    if (
        hub_mode == "subscribe"
        and hub_verify_token is not None
        and hub_challenge
        and hmac.compare_digest(hub_verify_token, token_esperado)
    ):
        return PlainTextResponse(hub_challenge)
    raise HTTPException(status.HTTP_403_FORBIDDEN, "verification failed")


@router.post("/whatsapp", status_code=status.HTTP_200_OK)
async def recibir_webhook(
    request: Request,
    service: RecepcionWhatsappServiceDep,
    crm_service: CrmServiceDep,
) -> dict[str, str]:
    cuerpo_crudo = await request.body()
    firma = request.headers.get("X-Hub-Signature-256")
    try:
        await service.procesar_webhook(cuerpo_crudo, firma, crm_service)
    except FirmaWebhookInvalidaError as error:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, str(error)) from error
    except PayloadWebhookInvalidoError as error:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(error)) from error
    return {"status": "ok"}


@router.get("/whatsapp/{tenant_public_id}", response_class=PlainTextResponse)
async def verificar_webhook_tenant(
    tenant_public_id: UUID,
    service: RecepcionWhatsappServiceDep,
    hub_mode: str | None = Query(default=None, alias="hub.mode"),
    hub_verify_token: str | None = Query(default=None, alias="hub.verify_token"),
    hub_challenge: str | None = Query(default=None, alias="hub.challenge"),
) -> PlainTextResponse:
    try:
        credenciales = await service.resolver_credenciales_por_tenant(tenant_public_id)
    except TenantWebhookNoEncontradoError as error:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(error)) from error
    if (
        hub_mode == "subscribe"
        and hub_verify_token is not None
        and hub_challenge
        and hmac.compare_digest(hub_verify_token, credenciales.verify_token)
    ):
        return PlainTextResponse(hub_challenge)
    raise HTTPException(status.HTTP_403_FORBIDDEN, "verification failed")


@router.post("/whatsapp/{tenant_public_id}", status_code=status.HTTP_200_OK)
async def recibir_webhook_tenant(
    tenant_public_id: UUID,
    request: Request,
    service: RecepcionWhatsappServiceDep,
    crm_service: CrmServiceDep,
) -> dict[str, str]:
    cuerpo_crudo = await request.body()
    firma = request.headers.get("X-Hub-Signature-256")
    try:
        credenciales = await service.resolver_credenciales_por_tenant(tenant_public_id)
        await service.procesar_webhook(
            cuerpo_crudo,
            firma,
            crm_service,
            secreto=credenciales.app_secret,
            tenant_id_esperado=credenciales.tenant_id,
        )
    except TenantWebhookNoEncontradoError as error:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(error)) from error
    except TenantWebhookNoCoincideError as error:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, str(error)) from error
    except FirmaWebhookInvalidaError as error:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, str(error)) from error
    except PayloadWebhookInvalidoError as error:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(error)) from error
    return {"status": "ok"}
