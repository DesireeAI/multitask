# bot_agents/appointment_agent.py
import asyncio
from datetime import datetime, timedelta
import pytz
from typing import Optional

from supabase import AsyncClient
from supabase.client import acreate_client
from config.config import SUPABASE_URL, SUPABASE_KEY
from tools.whatsapp_tools import send_whatsapp_message, _normalize_phone, _ensure_remotejid
from utils.logging_setup import setup_logging

logger = setup_logging()


async def _get_supabase() -> AsyncClient:
    """Inicializa cliente assíncrono do Supabase."""
    if not SUPABASE_URL or not SUPABASE_KEY:
        raise RuntimeError("SUPABASE_URL/SUPABASE_KEY ausentes")
    return await acreate_client(SUPABASE_URL, SUPABASE_KEY)


async def check_and_send_reminders() -> None:
    """
    Verifica consultas de amanhã (pagas) e envia lembretes via WhatsApp às 08:00 (America/Sao_Paulo).
    """
    sb = await _get_supabase()
    try:
        br_tz = pytz.timezone("America/Sao_Paulo")
        now = datetime.now(br_tz)

        # janela: [amanhã 00:00, depois de amanhã 00:00)
        tomorrow_start = (now + timedelta(days=1)).replace(hour=0, minute=0, second=0, microsecond=0)
        tomorrow_end = tomorrow_start + timedelta(days=1)

        # Supabase armazena TIMESTAMPTZ? Envie ISO com offset.
        start_iso = tomorrow_start.isoformat()
        end_iso = tomorrow_end.isoformat()

        # filtra por pago e intervalo de appointment_datetime
        resp = await (
            sb.table("clients")
            .select("*")
            .eq("payment_status", "pago")
            .gte("appointment_datetime", start_iso)
            .lt("appointment_datetime", end_iso)
            .execute()
        )

        rows = getattr(resp, "data", None) or []
        if not rows:
            logger.info("Sem consultas para amanhã com payment_status='pago'.")
            return

        for lead in rows:
            remotejid: Optional[str] = lead.get("remotejid")
            clinic_id: Optional[str] = lead.get("clinic_id")
            medico = lead.get("medico") or "Médico"
            consulta_type = lead.get("consulta_type") or "consulta"

            # número do telefone: preferir campo específico; senão, derive do remotejid
            phone_number = lead.get("phone_number")
            if not phone_number and remotejid:
                phone_number = remotejid.split("@", 1)[0]

            if not remotejid or not clinic_id:
                logger.warning(f"Pulando lead sem remotejid/clinic_id: {lead.get('id') or 'sem-id'}")
                continue

            # RLS contextual por clínica (se seu backend usa isso)
            try:
                await sb.rpc("set_current_clinic_id", {"clinic_id": clinic_id}).execute()
            except Exception as e:
                logger.warning(f"[{remotejid}] RPC set_current_clinic_id falhou: {e}")

            # parsing seguro do appointment_datetime
            appt_raw = lead.get("appointment_datetime")
            try:
                # fromisoformat aceita offset; se vier 'Z', troque por +00:00
                appt_dt = datetime.fromisoformat(str(appt_raw).replace("Z", "+00:00"))
            except Exception:
                logger.error(f"[{remotejid}] appointment_datetime inválido: {appt_raw!r}")
                continue

            # mensagem
            appt_date_str = appt_dt.strftime("%d/%m/%Y")
            appt_time_str = appt_dt.strftime("%H:%M")
            message = (
                f"Olá! Lembrete da sua {consulta_type} com {medico} amanhã, {appt_date_str} às {appt_time_str}. "
                "Chegue com 10 minutos de antecedência. Caso precise cancelar ou remarcar, entre em contato: wa.me/5537987654321."
            )

            # normaliza número e remotejid
            digits = _normalize_phone(phone_number) if phone_number else None
            rjid = _ensure_remotejid(remotejid, digits)

            ok = await send_whatsapp_message(digits or phone_number or "", message, remotejid=rjid, clinic_id=clinic_id)
            if ok:
                logger.info(f"[{remotejid}] Lembrete enviado para {appt_dt.isoformat()} ({medico})")
            else:
                logger.error(f"[{remotejid}] Falha ao enviar lembrete ({medico})")

    except Exception as e:
        logger.error(f"Erro em check_and_send_reminders: {e}")


async def start_appointment_reminder() -> None:
    """
    Loop diário: agenda execução de check_and_send_reminders() no próximo horário das 08:00 (America/Sao_Paulo).
    """
    logger.info("Iniciando tarefa de lembretes de consultas")
    br_tz = pytz.timezone("America/Sao_Paulo")

    while True:
        try:
            now = datetime.now(br_tz)
            next_run = now.replace(hour=8, minute=0, second=0, microsecond=0)
            if now >= next_run:
                next_run += timedelta(days=1)
            wait_seconds = max(0, (next_run - now).total_seconds())

            logger.debug(f"Próxima verificação de lembretes: {next_run.isoformat()}")
            await asyncio.sleep(wait_seconds)
            await check_and_send_reminders()
        except Exception as e:
            logger.error(f"Erro no loop de lembretes: {e}")
            # Espera 1 minuto antes de tentar novamente
            await asyncio.sleep(60)