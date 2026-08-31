import logging
import re
from typing import Any

from app.supabase_client import table
from app.whatsapp import WhatsAppError, send_text_message

logger = logging.getLogger("notifications")


def _digits(phone: str | None) -> str | None:
    if not phone:
        return None
    cleaned = re.sub(r"\D", "", phone)
    return cleaned or None


def _safe_send(to: str | None, body: str) -> None:
    to = _digits(to)
    if not to:
        logger.warning("Skipping WhatsApp send -- no usable phone number. Message: %s", body)
        return
    try:
        send_text_message(to, body)
    except WhatsAppError:
        logger.exception("Failed to send WhatsApp notification to %s", to)


def _user_by_id(user_id: str) -> dict[str, Any] | None:
    res = table("users").select("name, phone").eq("user_id", user_id).single().execute()
    return res.data


def _host_phone_and_name(host_uuid: str) -> tuple[str | None, str | None]:
    host_res = table("host").select("user_id").eq("host_uuid", host_uuid).single().execute()
    host_row = host_res.data
    if not host_row or not host_row.get("user_id"):
        return None, None
    user = _user_by_id(host_row["user_id"])
    if not user:
        return None, None
    return user.get("phone"), user.get("name")


# -- 1. Host onboarding -------------------------------------------------


def notify_host_onboarded(host_record: dict[str, Any]) -> None:
    """`host_record` is a row from hostiggo_testing_schema.host whose
    is_verified just flipped to true."""
    user_id = host_record.get("user_id")
    if not user_id:
        logger.warning("host record %s has no user_id, cannot notify", host_record.get("host_uuid"))
        return

    user = _user_by_id(user_id)
    if not user:
        logger.warning("no users row for user_id=%s", user_id)
        return

    name = user.get("name") or "there"
    body = (
        f"Hi {name}! 🎉 You're successfully onboarded as a host on Hostiggo. "
        f"You can now list your properties and start receiving bookings."
    )
    _safe_send(user.get("phone"), body)


# -- 2. New booking -------------------------------------------------------


def notify_booking_created(booking_record: dict[str, Any]) -> None:
    """`booking_record` is a newly inserted row from
    hostiggo_testing_schema.bookings."""
    host_uuid = booking_record.get("host_uuid")
    listing_id = booking_record.get("listing_id")
    guest_user_id = booking_record.get("user_id")

    if not host_uuid:
        logger.warning("booking %s has no host_uuid, cannot notify", booking_record.get("booking_id"))
        return

    host_phone, host_name = _host_phone_and_name(host_uuid)

    listing_title = None
    if listing_id is not None:
        listing_res = table("listings").select("title").eq("listing_id", listing_id).single().execute()
        listing_title = (listing_res.data or {}).get("title")

    guest_name = guest_phone = None
    if guest_user_id:
        guest = _user_by_id(guest_user_id)
        if guest:
            guest_name = guest.get("name")
            guest_phone = guest.get("phone")

    body = (
        f"Hi {host_name or 'there'}, you have a new booking! 📅\n"
        f"Property: {listing_title or listing_id}\n"
        f"Guest: {guest_name or 'N/A'}" + (f" ({guest_phone})" if guest_phone else "") + "\n"
        f"Check-in: {booking_record.get('start_date')}\n"
        f"Check-out: {booking_record.get('end_date')}\n"
        f"Guests: {booking_record.get('nom_guests')}\n"
        f"Amount: ₹{booking_record.get('amount')}"
    )
    _safe_send(host_phone, body)


# -- 3. Payment credited ---------------------------------------------------


def notify_payment_credited(payment_record: dict[str, Any]) -> None:
    """`payment_record` is a row from hostiggo_testing_schema.payment whose
    status just changed to a "credited" value (see
    settings.payment_credited_statuses)."""
    booking_id = payment_record.get("booking_id")
    if booking_id is None:
        logger.warning("payment %s has no booking_id, cannot notify", payment_record.get("payment_id"))
        return

    booking_res = (
        table("bookings").select("host_uuid, listing_id").eq("booking_id", booking_id).single().execute()
    )
    booking = booking_res.data
    if not booking or not booking.get("host_uuid"):
        logger.warning("no booking/host found for booking_id=%s", booking_id)
        return

    host_phone, host_name = _host_phone_and_name(booking["host_uuid"])

    listing_title = None
    if booking.get("listing_id") is not None:
        listing_res = (
            table("listings").select("title").eq("listing_id", booking["listing_id"]).single().execute()
        )
        listing_title = (listing_res.data or {}).get("title")

    payout_amount = payment_record.get("host_payout") or payment_record.get("amount")
    body = (
        f"Hi {host_name or 'there'}, a payment has been credited to your account. 💰\n"
        f"Amount: ₹{payout_amount}\n"
        f"Property: {listing_title or booking.get('listing_id')}\n"
        f"Booking ID: {booking_id}"
    )
    _safe_send(host_phone, body)
