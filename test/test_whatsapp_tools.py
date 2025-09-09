# tests/test_whatsapp_tools.py
import json
import pytest

import tools.whatsapp_tools as wtools
from tools.whatsapp_tools import send_whatsapp_message


# --- Fixtures de suporte ---

@pytest.fixture(autouse=True)  # <- function-scoped por padrão
def patch_openai_client(monkeypatch):
    """Evita inicializar cliente OpenAI real durante os testes."""
    class FakeClient:
        def __init__(self, *a, **kw): ...
    monkeypatch.setattr(wtools, "client", FakeClient())
    return


@pytest.fixture
def fake_session(monkeypatch):
    """Mock de aiohttp.ClientSession que captura URL/payload e retorna 200."""
    sent = {}

    class FakeResp:
        status = 200
        async def text(self):
            return "OK"
        async def __aenter__(self):
            return self
        async def __aexit__(self, exc_type, exc, tb):
            return False

    class FakeSession:
        def __init__(self, *args, **kwargs):
            ...
        async def __aenter__(self):
            return self
        async def __aexit__(self, exc_type, exc, tb):
            return False
        # ⚠️ post precisa ser síncrono e retornar um async context manager
        def post(self, url, json=None):
            sent["url"] = url
            sent["json"] = json
            return FakeResp()

    monkeypatch.setattr("tools.whatsapp_tools.aiohttp.ClientSession", FakeSession)
    return sent


@pytest.fixture(autouse=True)
def evo_url(monkeypatch):
    """Garante que EVOLUTION_API_URL está definido no módulo alvo."""
    monkeypatch.setattr("tools.whatsapp_tools.EVOLUTION_API_URL", "http://evo")
    return


# --- Testes ---

@pytest.mark.asyncio
async def test_send_whatsapp_message_normalizes_number_jid(monkeypatch, fake_session):
    async def fake_get_instance_details(clinic_id, phone_number, supabase=None):
        return {"instance_name": "inst01", "api_key": "k"}

    monkeypatch.setattr("tools.whatsapp_tools.get_instance_details", fake_get_instance_details)

    ok = await send_whatsapp_message(
        phone_number="5511999999999@s.whatsapp.net",
        message="olá",
        clinic_id="clinic-123",
    )

    assert ok is True
    assert fake_session["url"] == "http://evo/message/sendText/inst01"
    assert fake_session["json"]["number"] == "5511999999999"  # dígitos apenas
    assert fake_session["json"]["text"] == "olá"
    assert fake_session["json"]["options"]["presence"] == "composing"


@pytest.mark.asyncio
async def test_send_whatsapp_message_normalizes_number_human_format(monkeypatch, fake_session):
    async def fake_get_instance_details(clinic_id, phone_number, supabase=None):
        return {"instance_name": "inst01", "api_key": "k"}

    monkeypatch.setattr("tools.whatsapp_tools.get_instance_details", fake_get_instance_details)

    ok = await send_whatsapp_message(
        phone_number="+55 (11) 99999-9999",
        message="link [site](https://x.y)",
        clinic_id="clinic-123",
    )

    assert ok is True
    assert fake_session["url"] == "http://evo/message/sendText/inst01"
    assert fake_session["json"]["number"] == "5511999999999"
    assert fake_session["json"]["text"] == "link site: https://x.y"