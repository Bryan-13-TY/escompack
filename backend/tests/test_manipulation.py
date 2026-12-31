"""Pruebas de la manipulación de capturas: servicio y endpoints."""

from datetime import UTC, datetime
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import httpx
import pytest
from bson import ObjectId
from fastapi import FastAPI
from scapy.layers.inet import ICMP, IP
from scapy.layers.l2 import ARP, Ether
from scapy.packet import Raw

from app.api.v1.error_handlers import register_error_handlers
from app.api.v1.routers.manipulation import router_manipulation
from app.schemas.manipulation import PacketEdit
from app.services.manipulation import (
    CaptureFileError,
    CaptureNotFoundError,
    EditRejectedError,
    NS_PER_SECOND,
    ManipulationService,
    NothingToSaveError,
    PacketNotFoundError,
)
from app.services.packet_editor import FieldChange
from app.services.pcap_file import parse_pcap

pytestmark = pytest.mark.anyio

NOW = datetime(2026, 12, 18, 6, 30, 15, tzinfo=UTC)


class FakeCollection:
    """Colección en memoria con las operaciones que se usan."""

    def __init__(self, error: Exception | None = None) -> None:
        self.documents: list[dict[str, Any]] = []
        self.error = error

    async def find_one(self, query: dict[str, Any]) -> dict[str, Any] | None:
        return next((d for d in self.documents if d["_id"] == query["_id"]), None)

    async def insert_one(self, document: dict[str, Any]) -> SimpleNamespace:
        if self.error:
            raise self.error
        document["_id"] = ObjectId()
        self.documents.append(document)
        return SimpleNamespace(inserted_id=document["_id"])

    async def delete_one(self, query: dict[str, Any]) -> SimpleNamespace:
        before = len(self.documents)
        self.documents = [d for d in self.documents if d["_id"] != query["_id"]]
        return SimpleNamespace(deleted_count=before - len(self.documents))

    async def update_many(
        self, query: dict[str, Any], update: dict[str, Any]
    ) -> SimpleNamespace:
        [(key, value)] = query.items()
        matched = [d for d in self.documents if d.get(key) == value]
        for document in matched:
            document.update(update["$set"])
        return SimpleNamespace(modified_count=len(matched))


def _echo(seq: int) -> Ether:
    return Ether(src="00:11:22:33:44:55", dst="66:77:88:99:aa:bb") / IP(
        src="10.0.0.1", dst="10.0.0.2", ttl=64
    ) / ICMP(id=1, seq=seq) / Raw(b"datos")


def _change(header: str, field: str, value: object, manual: bool = False) -> FieldChange:
    return FieldChange(header=header, field=field, value=value, manual=manual)


def _edit(number: int, *changes: FieldChange) -> PacketEdit:
    return PacketEdit(number=number, changes=list(changes))


class Setup:
    """Una captura de 5 paquetes en disco y en el índice."""

    def __init__(self, directory: Path, build_pcap) -> None:
        self.directory = directory
        self.collection = FakeCollection()
        self.service = ManipulationService(
            directory, self.collection, clock=lambda: NOW
        )
        packets = [_echo(n) for n in range(5)]
        packets[2] = Ether(src="00:11:22:33:44:55", dst="ff:ff:ff:ff:ff:ff") / ARP(
            psrc="10.0.0.1", pdst="10.0.0.9"
        )
        self.original = build_pcap(packets)
        self.filename = "Capture_icmp_20261214_081347_860f2eb9.pcap"
        directory.mkdir(parents=True, exist_ok=True)
        (directory / self.filename).write_bytes(self.original)
        self.id = ObjectId()
        self.collection.documents.append({
            "_id": self.id,
            "filename": self.filename,
            "filepath": str(directory / self.filename),
            "protocol": "icmp",
            "packet_count": 5,
            "captured_at": datetime(2026, 12, 14, 8, 13, 47),
        })

    @property
    def capture_id(self) -> str:
        return str(self.id)


@pytest.fixture
def setup(tmp_path, build_pcap) -> Setup:
    return Setup(tmp_path / "captures", build_pcap)


# --- Consulta --------------------------------------------------------------

async def test_page_lists_the_packets_with_their_numbers(setup: Setup) -> None:
    page = await setup.service.page(setup.capture_id, offset=1, limit=2)

    assert (page.total, page.offset, page.limit) == (5, 1, 2)
    assert [row.number for row in page.packets] == [2, 3]
    assert page.packets[1].protocol == "arp"
    assert page.packets[0].source == "10.0.0.1"
    assert page.filename == setup.filename


async def test_page_past_the_end_is_empty(setup: Setup) -> None:
    page = await setup.service.page(setup.capture_id, offset=10, limit=20)

    assert page.packets == [] and page.total == 5


async def test_detail_returns_the_layers_and_timestamp(setup: Setup) -> None:
    detail = await setup.service.detail(setup.capture_id, 1)

    assert detail.number == 1
    assert detail.timestamp == 1_700_000_000.0
    assert [layer.name.value for layer in detail.packet.layers][0] == "link"
    assert detail.issues == []


@pytest.mark.parametrize("number", [0, 6, -1])
async def test_detail_of_a_missing_packet(setup: Setup, number: int) -> None:
    with pytest.raises(PacketNotFoundError):
        await setup.service.detail(setup.capture_id, number)


@pytest.mark.parametrize("capture_id", ["no-es-un-id", "", "0" * 24])
async def test_unknown_or_malformed_capture_ids(setup: Setup, capture_id: str) -> None:
    with pytest.raises(CaptureNotFoundError):
        await setup.service.page(capture_id, 0, 20)


async def test_capture_whose_file_is_gone(setup: Setup) -> None:
    (setup.directory / setup.filename).unlink()

    with pytest.raises(CaptureNotFoundError, match="ya no existe"):
        await setup.service.page(setup.capture_id, 0, 20)


async def test_index_pointing_outside_the_captures_directory(setup: Setup, tmp_path) -> None:
    outside = tmp_path / "otro.pcap"
    outside.write_bytes(setup.original)
    setup.collection.documents[0]["filepath"] = str(outside)

    with pytest.raises(CaptureNotFoundError):
        await setup.service.page(setup.capture_id, 0, 20)


async def test_corrupt_pcap_file(setup: Setup) -> None:
    (setup.directory / setup.filename).write_bytes(b"esto no es un pcap" * 3)

    with pytest.raises(CaptureFileError):
        await setup.service.page(setup.capture_id, 0, 20)


async def test_truncated_pcap_file(setup: Setup) -> None:
    (setup.directory / setup.filename).write_bytes(setup.original[:-5])

    with pytest.raises(CaptureFileError, match="cortado"):
        await setup.service.page(setup.capture_id, 0, 20)


# --- Descarga ----------------------------------------------------------------

async def test_file_points_to_the_stored_pcap(setup: Setup) -> None:
    capture = await setup.service.file(setup.capture_id)

    assert capture.path == setup.directory / setup.filename
    assert capture.filename == setup.filename


async def test_packets_returns_the_stored_frames_for_forwarding(setup: Setup) -> None:
    capture = await setup.service.packets(setup.capture_id)

    assert (capture.filename, capture.link_type) == (setup.filename, 1)
    assert len(capture.packets) == 5
    assert capture.packets[2].data == bytes(
        Ether(src="00:11:22:33:44:55", dst="ff:ff:ff:ff:ff:ff")
        / ARP(psrc="10.0.0.1", pdst="10.0.0.9")
    )
    assert capture.packets[1].timestamp_ns - capture.packets[0].timestamp_ns == NS_PER_SECOND


async def test_file_of_a_capture_whose_file_is_gone(setup: Setup) -> None:
    (setup.directory / setup.filename).unlink()

    with pytest.raises(CaptureNotFoundError, match="ya no existe"):
        await setup.service.file(setup.capture_id)


@pytest.mark.parametrize("capture_id", ["no-es-un-id", "0" * 24])
async def test_file_of_an_unknown_capture(setup: Setup, capture_id: str) -> None:
    with pytest.raises(CaptureNotFoundError):
        await setup.service.file(capture_id)


async def test_file_outside_the_captures_directory_is_not_served(
    setup: Setup, tmp_path
) -> None:
    outside = tmp_path / "secreto.pcap"
    outside.write_bytes(setup.original)
    setup.collection.documents[0]["filepath"] = str(outside)

    with pytest.raises(CaptureNotFoundError):
        await setup.service.file(setup.capture_id)


async def test_file_name_never_carries_directories(setup: Setup) -> None:
    setup.collection.documents[0]["filename"] = "../../etc/passwd.pcap"

    capture = await setup.service.file(setup.capture_id)

    assert capture.filename == "passwd.pcap"


# --- Vista previa ----------------------------------------------------------

async def test_preview_applies_changes_without_saving(setup: Setup) -> None:
    result = await setup.service.preview(
        setup.capture_id, 1, [_change("ipv4", "ttl", 5)]
    )

    assert result.valid and result.packet is not None
    assert list(setup.directory.iterdir()) == [setup.directory / setup.filename]
    assert len(setup.collection.documents) == 1


async def test_preview_of_an_invalid_change_explains_it(setup: Setup) -> None:
    result = await setup.service.preview(
        setup.capture_id, 1, [_change("ipv4", "dst", "999.1.1.1")]
    )

    assert not result.valid
    assert result.issues[0].code == "invalid_value"


# --- Guardado --------------------------------------------------------------

async def test_save_creates_a_derived_capture(setup: Setup) -> None:
    saved = await setup.service.save(
        setup.capture_id,
        [_edit(1, _change("ipv4", "ttl", 5)), _edit(4, _change("icmp", "seq", 99))],
    )

    assert saved.source_capture_id == setup.capture_id
    assert saved.modified_packets == [1, 4]
    assert saved.packet_count == 5
    assert saved.protocol.value == "icmp"
    assert saved.filename.startswith(
        "Capture_icmp_20261214_081347_860f2eb9_edit_20261218_063015_"
    )
    assert (setup.directory / saved.filename).exists()


async def test_save_keeps_the_original_untouched(setup: Setup) -> None:
    await setup.service.save(setup.capture_id, [_edit(1, _change("ipv4", "ttl", 5))])

    assert (setup.directory / setup.filename).read_bytes() == setup.original
    assert len(setup.collection.documents) == 2


async def test_unedited_packets_keep_their_bytes_and_timestamps(setup: Setup) -> None:
    saved = await setup.service.save(
        setup.capture_id, [_edit(2, _change("ethernet", "src", "aa:aa:aa:aa:aa:aa"))]
    )

    _, before = parse_pcap(setup.original)
    _, after = parse_pcap((setup.directory / saved.filename).read_bytes())
    assert len(after) == len(before)
    for number, (old, new) in enumerate(zip(before, after, strict=True), start=1):
        assert new.timestamp_ns == old.timestamp_ns
        assert (new.data == old.data) == (number != 2)
    assert after[1].data[6:12] == bytes.fromhex("aaaaaaaaaaaa")


async def test_edited_packet_changes_only_what_was_asked(setup: Setup) -> None:
    saved = await setup.service.save(
        setup.capture_id, [_edit(1, _change("ipv4", "ttl", 5))]
    )

    _, after = parse_pcap((setup.directory / saved.filename).read_bytes())
    packet = Ether(after[0].data)
    assert packet[IP].ttl == 5
    assert packet[ICMP].seq == 0 and packet[Raw].load == b"datos"


async def test_indexed_document_describes_the_derived_capture(setup: Setup) -> None:
    saved = await setup.service.save(
        setup.capture_id, [_edit(4, _change("ipv4", "ttl", 9))]
    )

    document = setup.collection.documents[-1]
    assert document["_id"] == ObjectId(saved.id)
    assert document["source_capture_id"] == setup.capture_id
    assert document["modified_packets"] == [4]
    assert document["captured_at"] == NOW
    assert document["filepath"] == str(setup.directory / saved.filename)


async def test_derived_capture_can_be_opened_and_edited_again(setup: Setup) -> None:
    first = await setup.service.save(
        setup.capture_id, [_edit(1, _change("ipv4", "ttl", 5))]
    )
    page = await setup.service.page(first.id, 0, 20)
    second = await setup.service.save(first.id, [_edit(2, _change("ipv4", "ttl", 6))])

    assert page.total == 5
    assert second.source_capture_id == first.id
    # El sufijo no se acumula: sigue habiendo un solo «_edit_».
    assert second.filename.count("_edit_") == 1


async def test_forced_incoherent_values_are_saved_with_the_force(setup: Setup) -> None:
    saved = await setup.service.save(
        setup.capture_id,
        [_edit(1, _change("icmp", "chksum", 0xBEEF, manual=True))],
    )

    _, after = parse_pcap((setup.directory / saved.filename).read_bytes())
    assert Ether(after[0].data)[ICMP].chksum == 0xBEEF


async def test_invalid_change_saves_nothing(setup: Setup) -> None:
    with pytest.raises(EditRejectedError) as raised:
        await setup.service.save(
            setup.capture_id,
            [_edit(1, _change("ipv4", "ttl", 5)),
             _edit(4, _change("ipv4", "dst", "no-es-ip"))],
        )

    assert list(raised.value.issues) == [4]
    assert raised.value.issues[4][0].code == "invalid_value"
    assert len(list(setup.directory.iterdir())) == 1
    assert len(setup.collection.documents) == 1


async def test_changes_that_leave_the_packet_equal_are_not_saved(setup: Setup) -> None:
    with pytest.raises(NothingToSaveError):
        await setup.service.save(setup.capture_id, [_edit(1, _change("ipv4", "ttl", 64))])


async def test_saving_a_missing_packet(setup: Setup) -> None:
    with pytest.raises(PacketNotFoundError):
        await setup.service.save(setup.capture_id, [_edit(9, _change("ipv4", "ttl", 5))])


async def test_failed_index_insert_removes_the_new_file(setup: Setup) -> None:
    setup.collection.insert_one = _failing_insert  # type: ignore[method-assign]

    with pytest.raises(RuntimeError):
        await setup.service.save(setup.capture_id, [_edit(1, _change("ipv4", "ttl", 5))])

    assert list(setup.directory.iterdir()) == [setup.directory / setup.filename]


async def _failing_insert(_document: dict[str, Any]) -> None:
    raise RuntimeError("Mongo caído")


# --- Borrado ---------------------------------------------------------------

async def test_delete_removes_the_document_and_the_file(setup: Setup) -> None:
    deleted = await setup.service.delete(setup.capture_id)

    assert deleted.id == setup.capture_id
    assert deleted.filename == setup.filename
    assert deleted.derived_updated == 0
    assert setup.collection.documents == []
    assert list(setup.directory.iterdir()) == []


async def test_deleted_capture_can_no_longer_be_opened(setup: Setup) -> None:
    await setup.service.delete(setup.capture_id)

    with pytest.raises(CaptureNotFoundError):
        await setup.service.page(setup.capture_id, 0, 20)
    with pytest.raises(CaptureNotFoundError):
        await setup.service.delete(setup.capture_id)


async def test_deleting_the_original_keeps_and_updates_its_derived_captures(
    setup: Setup,
) -> None:
    derived = await setup.service.save(
        setup.capture_id, [_edit(1, _change("ipv4", "ttl", 5))]
    )

    deleted = await setup.service.delete(setup.capture_id)

    assert deleted.derived_updated == 1
    [document] = setup.collection.documents
    assert document["_id"] == ObjectId(derived.id)
    assert document["source_capture_id"] is None
    assert document["source_filename"] == setup.filename
    assert document["modified_packets"] == [1]
    page = await setup.service.page(derived.id, 0, 20)
    assert page.total == 5


async def test_deleting_a_derived_capture_leaves_the_original(setup: Setup) -> None:
    derived = await setup.service.save(
        setup.capture_id, [_edit(1, _change("ipv4", "ttl", 5))]
    )

    deleted = await setup.service.delete(derived.id)

    assert deleted.filename == derived.filename
    [document] = setup.collection.documents
    assert document["_id"] == setup.id
    assert list(setup.directory.iterdir()) == [setup.directory / setup.filename]


async def test_delete_when_the_file_is_already_gone(setup: Setup) -> None:
    (setup.directory / setup.filename).unlink()

    await setup.service.delete(setup.capture_id)

    assert setup.collection.documents == []


async def test_delete_when_the_file_cannot_be_removed(
    setup: Setup, monkeypatch: pytest.MonkeyPatch
) -> None:
    def refuse(self: Path, missing_ok: bool = False) -> None:
        raise PermissionError("en uso")

    monkeypatch.setattr(Path, "unlink", refuse)

    await setup.service.delete(setup.capture_id)

    assert setup.collection.documents == []


async def test_delete_never_removes_files_outside_the_captures_directory(
    setup: Setup, tmp_path
) -> None:
    outside = tmp_path / "ajeno.pcap"
    outside.write_bytes(setup.original)
    setup.collection.documents[0]["filepath"] = str(outside)

    with pytest.raises(CaptureNotFoundError):
        await setup.service.delete(setup.capture_id)

    assert outside.exists()
    assert len(setup.collection.documents) == 1


@pytest.mark.parametrize("capture_id", ["xyz", str(ObjectId())])
async def test_delete_of_an_unknown_capture(setup: Setup, capture_id: str) -> None:
    with pytest.raises(CaptureNotFoundError):
        await setup.service.delete(capture_id)

    assert len(setup.collection.documents) == 1


# --- Endpoints -------------------------------------------------------------

def _app(service: ManipulationService) -> FastAPI:
    app = FastAPI()
    app.state.manipulation_service = service
    app.include_router(router_manipulation)
    register_error_handlers(app)
    return app


async def _request(setup: Setup, method: str, url: str, **kwargs) -> httpx.Response:
    transport = httpx.ASGITransport(app=_app(setup.service))
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        return await client.request(method, url, **kwargs)


async def test_endpoint_lists_packets(setup: Setup) -> None:
    response = await _request(
        setup, "GET", f"/api/manipulation/captures/{setup.capture_id}/packets?limit=2"
    )

    body = response.json()
    assert response.status_code == 200
    assert body["total"] == 5 and len(body["packets"]) == 2
    assert body["packets"][0]["number"] == 1


async def test_endpoint_page_size_defaults_to_twenty(setup: Setup) -> None:
    response = await _request(
        setup, "GET", f"/api/manipulation/captures/{setup.capture_id}/packets"
    )

    assert response.json()["limit"] == 20


async def test_endpoint_rejects_a_bad_page(setup: Setup) -> None:
    response = await _request(
        setup, "GET", f"/api/manipulation/captures/{setup.capture_id}/packets?limit=0"
    )

    assert response.status_code == 422


async def test_endpoint_packet_detail(setup: Setup) -> None:
    response = await _request(
        setup, "GET", f"/api/manipulation/captures/{setup.capture_id}/packets/1"
    )

    body = response.json()
    assert response.status_code == 200
    assert [layer["name"] for layer in body["packet"]["layers"]][0] == "link"


async def test_endpoint_unknown_capture_and_packet_are_404(setup: Setup) -> None:
    missing = await _request(setup, "GET", "/api/manipulation/captures/xyz/packets")
    packet = await _request(
        setup, "GET", f"/api/manipulation/captures/{setup.capture_id}/packets/50"
    )

    assert missing.status_code == packet.status_code == 404
    assert missing.json() == {"detail": "La captura no existe."}


async def test_endpoint_preview(setup: Setup) -> None:
    url = f"/api/manipulation/captures/{setup.capture_id}/packets/1/preview"
    ok = await _request(setup, "POST", url, json={"changes": [
        {"header": "ipv4", "field": "ttl", "value": 5}]})
    bad = await _request(setup, "POST", url, json={"changes": [
        {"header": "ipv4", "field": "ttl", "value": 999}]})

    assert ok.status_code == bad.status_code == 200
    assert ok.json()["valid"] is True
    assert bad.json()["valid"] is False
    assert bad.json()["issues"][0]["code"] == "invalid_value"


async def test_endpoint_save_returns_201_and_the_derived_capture(setup: Setup) -> None:
    response = await _request(
        setup, "POST", f"/api/manipulation/captures/{setup.capture_id}/save",
        json={"edits": [{"number": 1, "changes": [
            {"header": "ipv4", "field": "ttl", "value": 5}]}]},
    )

    body = response.json()
    assert response.status_code == 201
    assert body["source_capture_id"] == setup.capture_id
    assert body["modified_packets"] == [1]


async def test_endpoint_save_with_invalid_changes_is_422_with_the_packets(setup: Setup) -> None:
    response = await _request(
        setup, "POST", f"/api/manipulation/captures/{setup.capture_id}/save",
        json={"edits": [{"number": 2, "changes": [
            {"header": "ipv4", "field": "src", "value": "x"}]}]},
    )

    body = response.json()
    assert response.status_code == 422
    assert "No se guardó nada" in body["detail"]
    assert body["packets"]["2"][0]["code"] == "invalid_value"


async def test_endpoint_save_without_effective_changes_is_422(setup: Setup) -> None:
    response = await _request(
        setup, "POST", f"/api/manipulation/captures/{setup.capture_id}/save",
        json={"edits": [{"number": 1, "changes": [
            {"header": "ipv4", "field": "ttl", "value": 64}]}]},
    )

    assert response.status_code == 422
    assert "nada que guardar" in response.json()["detail"]


@pytest.mark.parametrize("body", [
    {"edits": []},
    {"edits": [{"number": 1, "changes": []}]},
    {"edits": [{"number": 0, "changes": [{"header": "a", "field": "b", "value": 1}]}]},
    {"edits": [{"number": 1, "changes": [{"header": "a", "field": "b", "value": 1}]},
               {"number": 1, "changes": [{"header": "a", "field": "b", "value": 1}]}]},
])
async def test_endpoint_save_validates_the_request(setup: Setup, body: dict) -> None:
    response = await _request(
        setup, "POST", f"/api/manipulation/captures/{setup.capture_id}/save", json=body
    )

    assert response.status_code == 422


async def test_endpoint_corrupt_file_is_500_with_a_message(setup: Setup) -> None:
    (setup.directory / setup.filename).write_bytes(b"x" * 30)

    response = await _request(
        setup, "GET", f"/api/manipulation/captures/{setup.capture_id}/packets"
    )

    assert response.status_code == 500
    assert "inválido" in response.json()["detail"]


async def test_endpoint_download_returns_the_exact_bytes(setup: Setup) -> None:
    response = await _request(
        setup, "GET", f"/api/manipulation/captures/{setup.capture_id}/download"
    )

    assert response.status_code == 200
    assert response.content == setup.original
    assert response.headers["content-type"] == "application/vnd.tcpdump.pcap"
    disposition = response.headers["content-disposition"]
    assert disposition.startswith("attachment")
    assert setup.filename in disposition


async def test_endpoint_download_of_a_derived_capture(setup: Setup) -> None:
    derived = await setup.service.save(
        setup.capture_id, [_edit(1, _change("ipv4", "ttl", 9))]
    )

    response = await _request(
        setup, "GET", f"/api/manipulation/captures/{derived.id}/download"
    )

    assert response.status_code == 200
    assert response.content == (setup.directory / derived.filename).read_bytes()
    assert parse_pcap(response.content)[1][0].data != parse_pcap(setup.original)[1][0].data


async def test_endpoint_download_of_a_missing_file_is_404(setup: Setup) -> None:
    (setup.directory / setup.filename).unlink()

    response = await _request(
        setup, "GET", f"/api/manipulation/captures/{setup.capture_id}/download"
    )

    assert response.status_code == 404
    assert "ya no existe" in response.json()["detail"]


async def test_endpoint_delete_returns_the_deleted_capture(setup: Setup) -> None:
    response = await _request(
        setup, "DELETE", f"/api/manipulation/captures/{setup.capture_id}"
    )

    assert response.status_code == 200
    assert response.json() == {
        "id": setup.capture_id, "filename": setup.filename, "derived_updated": 0,
    }
    assert setup.collection.documents == []


async def test_endpoint_delete_of_an_unknown_capture_is_404(setup: Setup) -> None:
    response = await _request(setup, "DELETE", f"/api/manipulation/captures/{ObjectId()}")

    assert response.status_code == 404
    assert response.json() == {"detail": "La captura no existe."}
