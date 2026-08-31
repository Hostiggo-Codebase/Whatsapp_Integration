# Hostiggo WhatsApp Notifications

Sends WhatsApp messages to hosts via the Meta WhatsApp Cloud API, triggered
automatically by Supabase Database Webhooks whenever the relevant row
changes in Postgres:

1. **Host onboarded** — `hostiggo_testing_schema.host.is_verified` flips `false -> true`.
2. **Property booked** — a new row is inserted into `hostiggo_testing_schema.bookings`.
3. **Payment credited** — `hostiggo_testing_schema.payment.status` moves into a
   "credited" value (configurable, see `PAYMENT_CREDITED_STATUSES`).

Because the trigger lives in Postgres (not in this app), the message fires
no matter which service wrote the row — this app, your main backend, a
payment gateway webhook handler, or a manual DB edit.

## How it works

```
Supabase Postgres row change
        |
        v  (trigger -> pg_net http_post, or Dashboard "Database Webhooks")
POST /webhooks/supabase   (this service)
        |
        v  looks up related rows (host -> users.phone, listings, bookings)
Meta WhatsApp Cloud API  ->  host's phone
```

## Setup

1. `cp .env.example .env` and fill in:
   - `SUPABASE_URL` / `SUPABASE_SERVICE_ROLE_KEY` — from your Supabase project settings.
   - `WEBHOOK_SECRET` — any long random string; must match what you configure
     as the `X-Webhook-Secret` header on each Supabase webhook.
   - `WHATSAPP_PHONE_NUMBER_ID` / `WHATSAPP_ACCESS_TOKEN` — from
     developers.facebook.com/apps -> your app -> WhatsApp -> API Setup.
   - `PAYMENT_CREDITED_STATUSES` — the actual label(s) your
     `transaction_status` enum uses for a successful/credited payment.

2. `pip install -r requirements.txt`

3. Run locally: `uvicorn main:app --reload` (or deploy it anywhere reachable
   from the public internet — Supabase needs to be able to POST to it).

4. Wire up the three Supabase Database Webhooks — **Dashboard -> Database ->
   Webhooks -> Create a new hook** (easiest, no SQL needed):

   | Name | Table | Events | Condition | URL | Headers |
   |---|---|---|---|---|---|
   | whatsapp-host-onboarded | `host` | Update | — (app filters on `is_verified`) | `<your-url>/webhooks/supabase` | `X-Webhook-Secret: <WEBHOOK_SECRET>` |
   | whatsapp-booking-created | `bookings` | Insert | — | `<your-url>/webhooks/supabase` | same |
   | whatsapp-payment-credited | `payment` | Insert, Update | — (app filters on `status`) | `<your-url>/webhooks/supabase` | same |

   Or, if you manage schema via SQL/CLI, run
   `supabase/migrations/0001_whatsapp_notification_webhooks.sql` (fill in the
   `<YOUR_SERVICE_URL>` / `<WEBHOOK_SECRET>` placeholders first). Requires
   the `pg_net` extension, which is enabled by default on Supabase projects.

## Notes / things to double check against your real project

- `payment.status` and `payouts.status` are `USER-DEFINED` enum types whose
  actual labels weren't in the schema dump — set `PAYMENT_CREDITED_STATUSES`
  to match your real `transaction_status` enum values (e.g. `success`,
  `completed`, `captured`...). If host payouts are actually driven by the
  separate `payouts` table instead of `payment`, swap the webhook/table and
  the query in `app/notifications.py::notify_payment_credited` accordingly.
- "Host onboarded" is inferred from `host.is_verified`. If onboarding in
  your product means something else (e.g. profile completion, first listing
  published), point the `host` webhook condition/column at that instead.
- WhatsApp phone numbers come from `users.phone`; digits are extracted with
  a simple regex — make sure numbers are stored with a country code.
- The Meta Cloud API's free-form `text` message
  (`app/whatsapp.py::send_text_message`) only works within a 24h customer
  service window opened by the user messaging you first. For the very
  first message to a host (e.g. onboarding), you'll likely need an
  **approved message template** instead — see
  `app/whatsapp.py::send_template_message`.
- Set `WHATSAPP_DRY_RUN=true` to log messages instead of calling Meta's API,
  useful for local testing without spending template sends.
