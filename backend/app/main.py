"""Aplicación FastAPI de ESCOMPack."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.responses import HTMLResponse

from app.api.v1.error_handlers import register_error_handlers
from app.api.v1.routers import router_capture, router_captures, router_database
from app.api.v1.routers.forwarding import router_forwarding
from app.api.v1.routers.manipulation import router_manipulation
from app.api.v1.routers.topology import router_topology
from app.api.v1.routers.topology_builder import router_topology_builder
from app.core.config import get_app_settings
from app.core.database import capture_collection, client, settings_collection
from app.services.capture_manager import CaptureManager
from app.services.capture_storage import CaptureStorage
from app.services.forwarding import ForwardingService, ForwardingSettings
from app.services.gns3_client import Gns3Client, get_gns3_settings
from app.services.gns3_connection import Gns3ConnectionService
from app.services.injector_client import InjectorClient
from app.services.manipulation import ManipulationService
from app.services.topology import TopologyService
from app.services.topology_deploy import DeploySettings, TopologyDeployService


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    """Crea los servicios compartidos al arrancar y los cierra al apagar."""
    settings = get_app_settings()
    async with Gns3Client(get_gns3_settings()) as gns3:
        # los datos del formulario (en MongoDB) sustituyen a los de .env
        connection = Gns3ConnectionService(
            gns3, settings_collection, settings.secret_key_file
        )
        await connection.load_saved()
        app.state.gns3_connection = connection
        storage = CaptureStorage(settings.captures_dir, capture_collection)
        manager = CaptureManager(source=gns3, sink=storage)
        manipulation = ManipulationService(settings.captures_dir, capture_collection)
        injector = InjectorClient(settings.injector_host, settings.injector_port)
        forwarding = ForwardingService(
            gns3,
            manipulation,
            injector,
            ForwardingSettings(
                compute_id=settings.forwarding_compute_id,
                tunnel_host=settings.forwarding_tunnel_host,
                cloud_port=settings.forwarding_cloud_port,
                source_port=settings.forwarding_source_port,
                settle_seconds=settings.forwarding_settle_seconds,
            ),
        )
        app.state.capture_manager = manager
        app.state.topology_service = TopologyService(gns3)
        app.state.manipulation_service = manipulation
        app.state.injector = injector
        app.state.forwarding_service = forwarding
        deployer = TopologyDeployService(
            gns3,
            DeploySettings(
                compute_id=settings.topology_compute_id,
                max_routers=settings.topology_max_routers,
            ),
        )
        app.state.topology_deploy_service = deployer
        try:
            yield
        finally:
            await forwarding.aclose()
            await deployer.aclose()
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
escom_pack.include_router(router=router_forwarding)
escom_pack.include_router(router=router_topology_builder)
register_error_handlers(escom_pack)
