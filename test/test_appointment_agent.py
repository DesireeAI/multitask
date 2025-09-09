# tests/test_appointment_agent.py
import json
from datetime import datetime, timedelta
import pytz
import pytest

import bot_agents.appointment_agent as agent


# ------- Fakes utilitários -------

class _FakeQuery:
    """
    Emula chain do supabase: table(...).select(...).eq(...).gte(...).lt(...).execute()
    """
    def __init__(self, rows):
        self._rows = rows

    def select(self, *_a, **_k): return self
    def eq(self, *_a, **_k): return self
    def gte(self, *_a, **_k): return self
    def lt(self, *_a, **_k): return self

    async def execute(self):
        class R: ...
        r = R()
        r.data = self._rows
        return r


class _FakeSB:
    def __init__(self, rows):
        self._rows = rows

    def table(self, *_a, **_k):
        return _FakeQuery(self._rows)

    def rpc(self, *_a, **_k):
        class _RPC:
            async def execute(self_inner):
                class R: ...
                r = R()
                r.data = {"ok": True}
                return r
        return _RPC()


@pytest.mark.asyncio
async def test_check_and_send_reminders_sends_message(monkeypatch):
    br_tz = pytz.timezone("America/Sao_Paulo")
    now = datetime.now(br_tz)
    tomorrow = (now + timedelta(days=1)).replace(hour=10, minute=15, second=0, microsecond=0)
    appt_iso = tomorrow.isoformat()

    rows = [{
        "remotejid": "5511999999999@s.whatsapp.net",
        "clinic_id": "clinic-123",
        "payment_status": "pago",
        "appointment_datetime": appt_iso,
        "medico": "Dra. Ana",
        "consulta_type": "otorrino",
        "phone_number": "55 (11) 99999-9999"
    }]

    # _get_supabase precisa ser awaitable
    async def _fake_get_supabase():
        return _FakeSB(rows)
    monkeypatch.setattr(agent, "_get_supabase", _fake_get_supabase)

    sent = {}
    async def fake_send(number, message, remotejid=None, clinic_id=None, **_):
        sent["number"] = number
        sent["message"] = message
        sent["remotejid"] = remotejid
        sent["clinic_id"] = clinic_id
        return True
    monkeypatch.setattr(agent, "send_whatsapp_message", fake_send)

    await agent.check_and_send_reminders()

    # Número deve estar normalizado para dígitos
    assert sent["number"] == "5511999999999"
    assert sent["remotejid"] == "5511999999999@s.whatsapp.net"
    assert sent["clinic_id"] == "clinic-123"
    assert tomorrow.strftime("%d/%m/%Y") in sent["message"]
    assert tomorrow.strftime("%H:%M") in sent["message"]
    assert "Dra. Ana" in sent["message"]
    assert "otorrino" in sent["message"]


@pytest.mark.asyncio
async def test_check_and_send_reminders_no_rows(monkeypatch):
    async def _fake_get_supabase_empty():
        return _FakeSB(rows=[])
    monkeypatch.setattr(agent, "_get_supabase", _fake_get_supabase_empty)

    calls = {"count": 0}
    async def fake_send(*a, **k):
        calls["count"] += 1
        return True
    monkeypatch.setattr(agent, "send_whatsapp_message", fake_send)

    await agent.check_and_send_reminders()
    assert calls["count"] == 0


@pytest.mark.asyncio
async def test_check_and_send_reminders_invalid_datetime(monkeypatch):
    rows = [{
        "remotejid": "5511999999999@s.whatsapp.net",
        "clinic_id": "clinic-123",
        "payment_status": "pago",
        "appointment_datetime": "not-a-date",
        "medico": "Dr. X",
        "consulta_type": "consulta",
        "phone_number": "5511999999999"
    }]

    async def _fake_get_supabase_bad():
        return _FakeSB(rows)
    monkeypatch.setattr(agent, "_get_supabase", _fake_get_supabase_bad)

    calls = {"count": 0}
    async def fake_send(*a, **k):
        calls["count"] += 1
        return True
    monkeypatch.setattr(agent, "send_whatsapp_message", fake_send)

    await agent.check_and_send_reminders()
    assert calls["count"] == 0