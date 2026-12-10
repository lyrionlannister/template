"""Webhook de WhatsApp (Meta Cloud API): verificación y recepción.

Público por diseño (la verificación es la firma HMAC, no una sesión):
ningún navegador lo llama, así que no exige autenticación ni CSRF.
Distinto del webhook de billing (`/billing/webhooks/wompi`): ese es de
Wompi, este es de Meta. No confundirlos.

- GET `/webhooks/whatsapp`: Meta verifica la URL con `hub.mode`,
  `hub.verify_token` y `hub.challenge`. Si el modo es `subscribe` y el
  token coincide con `WHATSAPP_VERIFY_TOKEN`, se devuelve el challenge
  tal cual (texto plano); si no, 403.
- POST `/webhooks/whatsapp`: Meta envía los eventos. La firma
  `X-Hub-Signature-256` se verifica con el app secret antes de parsear;
  firma inválida 401, JSON inválido 400. Un 200 no significa que cada
  mensaje se enrutara: los que no se pueden enrutar se ignoran y se
  registran, para no provocar reintentos de Meta.
"""

import hmac

from fastapi import APIRouter, HTTPException, Query, Request, status
from fastapi.responses import PlainTextResponse

from app.core.config.settings import get_settings
from app.crm.dependencies import CrmServiceDep
from app.messaging.dependencies import RecepcionWhatsappServiceDep
from app.messaging.exceptions import (
    FirmaWebhookInvalidaError,
    PayloadWebhookInvalidoError,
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
