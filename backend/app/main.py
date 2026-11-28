import logging

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import get_settings
from app.routers import admin, admin_platform, ai, auth, billing, bookings, care, checkins, clinic, cron, exercises, health, insights, notifications, physios, platform, practice, queue, records, seo, staff, twin, webhooks
from app.services import push  # noqa: F401  (registers the after-commit push hook)

settings = get_settings()
logging.basicConfig(level=logging.INFO if settings.is_dev else logging.WARNING)

app = FastAPI(
    title=settings.app_name,
    version="0.1.0",
    docs_url="/docs" if settings.is_dev else None,
    redoc_url=None,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(health.router)
app.include_router(platform.router)
app.include_router(auth.router)
app.include_router(physios.router)
app.include_router(physios.clinics_router)
app.include_router(bookings.router)
app.include_router(clinic.router)
app.include_router(admin.router)
app.include_router(admin_platform.router)
app.include_router(queue.router)
app.include_router(records.router)
app.include_router(twin.router)
app.include_router(ai.router)
app.include_router(exercises.router)
app.include_router(care.router)
app.include_router(checkins.router)
app.include_router(notifications.router)
app.include_router(billing.router)
app.include_router(billing.me_router)
app.include_router(billing.prices_router)
app.include_router(billing.packages_router)
app.include_router(insights.router)
app.include_router(practice.router)
app.include_router(staff.router)
app.include_router(cron.router)
app.include_router(webhooks.router)
app.include_router(seo.router)
