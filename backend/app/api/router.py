from fastapi import APIRouter

from app.api import auth, email_config, fixed_costs, invoices, portals, scheduler, settings, yuki

api_router = APIRouter()
api_router.include_router(auth.router)
api_router.include_router(settings.router)
api_router.include_router(invoices.router)
api_router.include_router(email_config.router)
api_router.include_router(portals.router)
api_router.include_router(fixed_costs.router)
api_router.include_router(scheduler.router)
api_router.include_router(yuki.router)
