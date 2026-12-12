"""Central API v1 router aggregating all GAITH domain routers."""

from fastapi import APIRouter

from app.routes import (
    audit,
    beneficiaries,
    deliveries,
    devices,
    discovery,
    donations,
    geography,
    identity,
    inventory,
    missions,
    needs,
    mesh,
    offline,
    organizations,
    public,
    reports,
    transfers,
    volunteers,
)

api_router = APIRouter()
api_router.include_router(identity.router)
api_router.include_router(organizations.router)
api_router.include_router(geography.router)
api_router.include_router(reports.router)
api_router.include_router(beneficiaries.router)
api_router.include_router(needs.router)
api_router.include_router(public.router)
api_router.include_router(donations.router)
api_router.include_router(inventory.router)
api_router.include_router(transfers.router)
api_router.include_router(missions.router)
api_router.include_router(volunteers.router)
api_router.include_router(deliveries.router)
api_router.include_router(devices.router)
api_router.include_router(offline.router)
api_router.include_router(mesh.router)
api_router.include_router(discovery.router)
api_router.include_router(audit.router)
