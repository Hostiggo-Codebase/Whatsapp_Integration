import logging
from typing import Any, Literal

from fastapi import APIRouter, Header, HTTPException, Request
from pydantic import BaseModel

from app.config import settings
from app.notifications import (
    notify_booking_created,
    notify_host_onboarded,
    notify_payment_credited,
)

logger = logging.getLogger("webhooks")

router = APIRouter(prefix="/webhooks", tags=["webhooks"])


class SupabaseWebhookPayload(BaseModel):
    type: Literal["INSERT", "UPDATE", "DELETE"]
    table: str
    schema_: str | None = None
    record: dict[str, Any] | None = None
    old_record: dict[str, Any] | None = None

    model_config = {"populate_by_name": True}


def _verify_secret(x_webhook_secret: str | None) -> None:
    if settings.webhook_secret and x_webhook_secret != settings.webhook_secret:
        raise HTTPException(status_code=401, detail="invalid webhook secret")


@router.post("/supabase")
async def supabase_webhook(request: Request, x_webhook_secret: str | None = Header(default=None)):
    """Single endpoint for all three Supabase Database Webhooks. Configure
    three webhooks in the Supabase Dashboard (Database -> Webhooks), each
    pointing here, with an `X-Webhook-Secret: <WEBHOOK_SECRET>` header:

      1. host      | UPDATE | condition: is_verified  -> host onboarded
      2. bookings  | INSERT                            -> new booking
      3. payment   | UPDATE | condition: status        -> payment credited
    """
    _verify_secret(x_webhook_secret)

    raw = await request.json()
    # Supabase sends `schema`, which shadows BaseModel.schema(); normalize it.
    if "schema" in raw:
        raw["schema_"] = raw.pop("schema")
    payload = SupabaseWebhookPayload.model_validate(raw)

    record = payload.record or {}

    try:
        if payload.table == "host" and payload.type in ("INSERT", "UPDATE"):
            was_verified = bool((payload.old_record or {}).get("is_verified"))
            is_verified = bool(record.get("is_verified"))
            if is_verified and not was_verified:
                notify_host_onboarded(record)
            return {"ok": True}

        if payload.table == "bookings" and payload.type == "INSERT":
            notify_booking_created(record)
            return {"ok": True}

        if payload.table == "payment" and payload.type in ("INSERT", "UPDATE"):
            old_status = str((payload.old_record or {}).get("status") or "").lower()
            new_status = str(record.get("status") or "").lower()
            credited = settings.payment_credited_status_set()
            if new_status in credited and old_status not in credited:
                notify_payment_credited(record)
            return {"ok": True}
    except Exception:
        # Never surface a 5xx to Supabase for a notification-side failure --
        # that just triggers pointless webhook retries. Log and ack instead.
        logger.exception("Failed handling webhook for table=%s type=%s", payload.table, payload.type)
        return {"ok": False}

    logger.info("Ignoring webhook for table=%s type=%s", payload.table, payload.type)
    return {"ok": True, "ignored": True}
