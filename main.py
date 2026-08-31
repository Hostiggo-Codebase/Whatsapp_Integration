import logging

from fastapi import FastAPI

from app.webhooks import router as webhooks_router

_handler = logging.StreamHandler()
_handler.setFormatter(logging.Formatter("%(levelname)s:%(name)s:%(message)s"))
for _name in ("whatsapp", "notifications", "webhooks"):
    _logger = logging.getLogger(_name)
    _logger.setLevel(logging.INFO)
    _logger.addHandler(_handler)
    _logger.propagate = False

app = FastAPI(title="Hostiggo WhatsApp Notifications")

app.include_router(webhooks_router)


@app.get("/health")
def health():
    return {"status": "ok"}
