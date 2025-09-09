from datetime import datetime, timezone
import pytest

from models.lead_data import LeadData

# --- Tests telefone normalization ---
@pytest.mark.parametrize(
    "raw,expected",
    [
        ("+55 (11) 99999-8888", "5511999998888"),
        ("5511999998888@s.whatsapp.net", "5511999998888"),
        ("  +351 912 345 678  ", "351912345678"),
        ("(21) 2222-3333", "2122223333"),
        ("", None),
        (None, None),
    ],
)
def test_telefone_normalization(raw, expected):
    m = LeadData(remotejid="5511999998888@s.whatsapp.net", telefone=raw)
    assert m.telefone == expected


def test_appointment_datetime_from_iso_z():
    iso = "2025-09-09T10:15:30Z"
    m = LeadData(remotejid="x@y", appointment_datetime=iso)
    assert isinstance(m.appointment_datetime, datetime)
    # deve ser timezone-aware em UTC
    assert m.appointment_datetime.tzinfo is not None
    assert m.appointment_datetime.astimezone(timezone.utc) == datetime(
        2025, 9, 9, 10, 15, 30, tzinfo=timezone.utc
    )


def test_appointment_datetime_from_iso_offset():
    iso = "2025-09-09T12:00:00+02:00"
    m = LeadData(remotejid="x@y", appointment_datetime=iso)
    assert m.appointment_datetime.isoformat() == "2025-09-09T12:00:00+02:00"


def test_appointment_datetime_from_datetime_obj():
    dt = datetime(2025, 9, 9, 10, 0, 0, tzinfo=timezone.utc)
    m = LeadData(remotejid="x@y", appointment_datetime=dt)
    assert m.appointment_datetime == dt


def test_appointment_datetime_via_alias_data_horario():
    m = LeadData(remotejid="x@y", data_horario="2025-09-10T08:30:00Z")
    assert m.appointment_datetime == datetime(2025, 9, 10, 8, 30, 0, tzinfo=timezone.utc)


def test_appointment_datetime_invalid_returns_none():
    m = LeadData(remotejid="x@y", appointment_datetime="not-a-date")
    assert m.appointment_datetime is None


def test_extra_fields_are_ignored():
    # Como model_config.extra="ignore", campos desconhecidos não quebram
    m = LeadData(remotejid="x@y", telefone="(11) 2345-6789", foo="bar")
    assert m.telefone == "1123456789"
    assert not hasattr(m, "foo")

# --- Teste data Normalizetion ---
@pytest.mark.parametrize(
    "raw,expected",
    [
        ("2025-09-10T08:30:00Z", datetime(2025, 9, 10, 8, 30, 0, tzinfo=timezone.utc)),
        # 10:30 em +02:00 == 08:30 UTC
        ("2025-09-10T10:30:00+02:00", datetime(2025, 9, 10, 8, 30, 0, tzinfo=timezone.utc)),
        (datetime(2025, 9, 10, 12, 0, 0, tzinfo=timezone.utc), datetime(2025, 9, 10, 12, 0, 0, tzinfo=timezone.utc)),
    ],
)
def test_appointment_datetime_valid_formats(raw, expected):
    m = LeadData(remotejid="test@jid", appointment_datetime=raw)
    assert isinstance(m.appointment_datetime, datetime)
    assert m.appointment_datetime.astimezone(timezone.utc) == expected


def test_appointment_datetime_via_alias():
    m = LeadData(remotejid="test@jid", data_horario="2025-09-11T15:00:00Z")
    assert isinstance(m.appointment_datetime, datetime)
    assert m.appointment_datetime == datetime(2025, 9, 11, 15, 0, 0, tzinfo=timezone.utc)


@pytest.mark.parametrize("raw", ["", None, "not-a-date"])
def test_appointment_datetime_invalid_or_empty(raw):
    m = LeadData(remotejid="test@jid", appointment_datetime=raw)
    assert m.appointment_datetime is None