import logging

import httpx

from app.config import settings

logger = logging.getLogger("whatsapp")


class WhatsAppError(RuntimeError):
    pass


def send_text_message(to: str, body: str) -> None:
    """Send a free-form text message via the Meta WhatsApp Cloud API.

    `to` must be a phone number in international format without '+' (e.g. 919876543210).
    Free-form text only works within the 24h customer-service window; for the very first
    contact with a new user, swap this for send_template_message with an approved template.
    """
    if settings.whatsapp_dry_run:
        logger.info("[DRY RUN] WhatsApp -> %s: %s", to, body)
        return

    if not settings.whatsapp_phone_number_id or not settings.whatsapp_access_token:
        raise WhatsAppError("WHATSAPP_PHONE_NUMBER_ID / WHATSAPP_ACCESS_TOKEN not configured")

    url = (
        f"https://graph.facebook.com/{settings.whatsapp_api_version}"
        f"/{settings.whatsapp_phone_number_id}/messages"
    )
    payload = {
        "messaging_product": "whatsapp",
        "to": to,
        "type": "text",
        "text": {"body": body},
    }
    headers = {"Authorization": f"Bearer {settings.whatsapp_access_token}"}

    try:
        response = httpx.post(url, json=payload, headers=headers, timeout=10)
        response.raise_for_status()
    except httpx.HTTPStatusError as exc:
        logger.error("WhatsApp API error %s: %s", exc.response.status_code, exc.response.text)
        raise WhatsAppError(f"WhatsApp API error: {exc.response.text}") from exc
    except httpx.HTTPError as exc:
        logger.error("WhatsApp API request failed: %s", exc)
        raise WhatsAppError(str(exc)) from exc


def send_template_message(to: str, template_name: str, language_code: str, components: list | None = None) -> None:
    """Send a pre-approved template message (required to initiate contact outside the 24h window)."""
    if settings.whatsapp_dry_run:
        logger.info("[DRY RUN] WhatsApp template -> %s: %s (%s)", to, template_name, components)
        return

    if not settings.whatsapp_phone_number_id or not settings.whatsapp_access_token:
        raise WhatsAppError("WHATSAPP_PHONE_NUMBER_ID / WHATSAPP_ACCESS_TOKEN not configured")

    url = (
        f"https://graph.facebook.com/{settings.whatsapp_api_version}"
        f"/{settings.whatsapp_phone_number_id}/messages"
    )
    payload = {
        "messaging_product": "whatsapp",
        "to": to,
        "type": "template",
        "template": {
            "name": template_name,
            "language": {"code": language_code},
            **({"components": components} if components else {}),
        },
    }
    headers = {"Authorization": f"Bearer {settings.whatsapp_access_token}"}

    try:
        response = httpx.post(url, json=payload, headers=headers, timeout=10)
        response.raise_for_status()
    except httpx.HTTPStatusError as exc:
        logger.error("WhatsApp API error %s: %s", exc.response.status_code, exc.response.text)
        raise WhatsAppError(f"WhatsApp API error: {exc.response.text}") from exc
    except httpx.HTTPError as exc:
        logger.error("WhatsApp API request failed: %s", exc)
        raise WhatsAppError(str(exc)) from exc
