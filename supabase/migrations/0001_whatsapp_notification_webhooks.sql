-- Supabase Database Webhooks for the WhatsApp notification service.
--
-- EASIEST PATH: Supabase Dashboard -> Database -> Webhooks -> Create a new hook,
-- for each of the three rows below. The dashboard writes triggers identical to
-- these for you, so you can skip this file entirely and do it by hand there.
-- This file exists for CLI / infra-as-code / self-hosted setups where you want
-- the webhooks committed to the repo.
--
-- Replace <YOUR_SERVICE_URL> with the deployed URL of this FastAPI service,
-- e.g. https://whatsapp-notifications.yourdomain.com
-- Replace <WEBHOOK_SECRET> with the same value as WEBHOOK_SECRET in .env

-- One trigger function, reused by all three tables. The receiving service
-- (app/webhooks.py) decides what counts as "host onboarded" / "payment
-- credited" from the record contents, e.g. is_verified flipping false -> true.
create or replace function hostiggo_testing_schema.notify_whatsapp_service()
returns trigger
language plpgsql
security definer
as $$
declare
  service_url text := '<YOUR_SERVICE_URL>/webhooks/supabase';
  secret text := '<WEBHOOK_SECRET>';
begin
  perform net.http_post(
    url := service_url,
    headers := jsonb_build_object('Content-Type', 'application/json', 'X-Webhook-Secret', secret),
    body := jsonb_build_object(
      'type', tg_op,
      'table', tg_table_name,
      'schema', tg_table_schema,
      'record', to_jsonb(new),
      'old_record', case when tg_op = 'UPDATE' then to_jsonb(old) else null end
    )
  );
  return new;
end;
$$;

drop trigger if exists whatsapp_notify_host on hostiggo_testing_schema.host;
create trigger whatsapp_notify_host
  after update on hostiggo_testing_schema.host
  for each row
  execute function hostiggo_testing_schema.notify_whatsapp_service();

drop trigger if exists whatsapp_notify_booking on hostiggo_testing_schema.bookings;
create trigger whatsapp_notify_booking
  after insert on hostiggo_testing_schema.bookings
  for each row
  execute function hostiggo_testing_schema.notify_whatsapp_service();

drop trigger if exists whatsapp_notify_payment on hostiggo_testing_schema.payment;
create trigger whatsapp_notify_payment
  after insert or update on hostiggo_testing_schema.payment
  for each row
  execute function hostiggo_testing_schema.notify_whatsapp_service();

-- Note: requires the `pg_net` extension (enabled by default on Supabase projects):
--   create extension if not exists pg_net with schema extensions;
