"""Aplicación FastAPI de ESCOMPack."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.responses import HTMLResponse

from app.api.v1.error_handlers import register_error_handlers
from app.api.v1.routers import router_capture, router_captures, router_database
from app.api.v1.routers.manipulation import router_manipulation
from app.api.v1.routers.topology import router_topology
from app.core.config import get_app_settings
from app.core.database import capture_collection, client
from app.services.capture_manager import CaptureManager
from app.services.capture_storage import CaptureStorage
from app.services.gns3_client import Gns3Client, get_gns3_settings
from app.services.manipulation import ManipulationService
from app.services.topology import TopologyService


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    """Crea los servicios compartidos al arrancar y los cierra al apagar."""
    async with Gns3Client(get_gns3_settings()) as gns3:
        storage = CaptureStorage(get_app_settings().captures_dir, capture_collection)
        manager = CaptureManager(source=gns3, sink=storage)
        app.state.capture_manager = manager
        app.state.topology_service = TopologyService(gns3)
        app.state.manipulation_service = ManipulationService(
            get_app_settings().captures_dir, capture_collection
        )
        try:
            yield
        finally:
            await manager.shutdown()
    await client.close()


escom_pack = FastAPI(title="Backend para ESCOMPack", lifespan=lifespan)

@escom_pack.get("/", tags=["Root"])
async def _root() -> HTMLResponse:
    """Endpoint base de la API."""
    return HTMLResponse(
        content="<h1 style='text-align: center'>Backend de la aplicación web.</h1>"
    )


escom_pack.include_router(router=router_capture)
escom_pack.include_router(router=router_database)
escom_pack.include_router(router=router_captures)
escom_pack.include_router(router=router_topology)
escom_pack.include_router(router=router_manipulation)
register_error_handlers(escom_pack)
