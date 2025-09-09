import json
from datetime import datetime, timezone
import pytest

from tools.extract_lead_info import extract_lead_info


@pytest.mark.asyncio
async def test_extract_lead_info_with_appointment_utc(monkeypatch):
    calls = []

    async def fake_upsert_lead(remotejid, lead_data):
        calls.append((remotejid, lead_data))

    monkeypatch.setattr("tools.extract_lead_info.upsert_lead", fake_upsert_lead)

    remotejid = "5511999999999@s.whatsapp.net"
    metadata = {"appointment_datetime": "2025-09-10T10:30:00Z", "name": "maria", "email": "maria@example.com"}

    out = await extract_lead_info("mensagem livre", remotejid=remotejid, metadata=metadata)
    data = json.loads(out)

    assert "appointment_datetime" in data
    assert data["appointment_datetime"].endswith("+00:00")


    assert data["idioma"] == "português"
    assert data["remotejid"] == remotejid


    assert len(calls) == 1
    rjid, lead = calls[0]
    assert rjid == remotejid

    assert lead.appointment_datetime == datetime(2025, 9, 10, 10, 30, tzinfo=timezone.utc)


@pytest.mark.asyncio
async def test_extract_lead_info_with_appointment_offset(monkeypatch):
    calls = []

    async def fake_upsert_lead(remotejid, lead_data):
        calls.append((remotejid, lead_data))

    monkeypatch.setattr("tools.extract_lead_info.upsert_lead", fake_upsert_lead)

    remotejid = "user@s.whatsapp.net"

    metadata = {"appointment_datetime": "2025-09-10T10:30:00+02:00"}

    out = await extract_lead_info("msg", remotejid=remotejid, metadata=metadata)
    data = json.loads(out)


    assert "appointment_datetime" in data


    dt = datetime.fromisoformat(data["appointment_datetime"])
    assert dt.astimezone(timezone.utc) == datetime(2025, 9, 10, 8, 30, tzinfo=timezone.utc)


    assert len(calls) == 1
    _, lead = calls[0]
    assert lead.appointment_datetime.astimezone(timezone.utc) == datetime(2025, 9, 10, 8, 30, tzinfo=timezone.utc)


@pytest.mark.asyncio
async def test_extract_lead_info_invalid_datetime(monkeypatch):
    calls = []

    async def fake_upsert_lead(remotejid, lead_data):
        calls.append((remotejid, lead_data))

    monkeypatch.setattr("tools.extract_lead_info.upsert_lead", fake_upsert_lead)

    out = await extract_lead_info("msg", remotejid="x@y", metadata={"appointment_datetime": "not-a-date"})
    data = json.loads(out)


    assert "appointment_datetime" not in data

    assert len(calls) == 1
    _, lead = calls[0]
    assert lead.appointment_datetime is None