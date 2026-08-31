from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # Supabase
    supabase_url: str = ""
    supabase_service_role_key: str = ""
    supabase_schema: str = "hostiggo_testing_schema"

    # Shared secret this service expects on every incoming Supabase
    # Database Webhook call, sent as the "X-Webhook-Secret" header.
    webhook_secret: str = ""

    # Meta WhatsApp Cloud API
    whatsapp_api_version: str = "v21.0"
    whatsapp_phone_number_id: str = ""
    whatsapp_access_token: str = ""
    whatsapp_business_account_id: str = ""
    whatsapp_dry_run: bool = False

    # payment.status values (from the `transaction_status` enum) that count
    # as "credited" -- adjust to match your actual enum labels.
    payment_credited_statuses: str = "success,completed,paid,captured"

    def payment_credited_status_set(self) -> set[str]:
        return {s.strip().lower() for s in self.payment_credited_statuses.split(",") if s.strip()}


settings = Settings()
