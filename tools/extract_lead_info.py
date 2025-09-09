import re
import json
from typing import Dict, Optional
from datetime import datetime

from models.lead_data import LeadData
from utils.logging_setup import setup_logging
from tools.supabase_tools import upsert_lead

logger = setup_logging()


async def extract_lead_info(
    message: str,
    remotejid: Optional[str] = None,
    pushName: Optional[str] = None,
    metadata: Optional[Dict] = None,
) -> str:
    """Extrai informações de paciente de uma mensagem/metadata e retorna JSON."""
    logger.debug(
        f"Executing extract_lead_info for message: {message}, remotejid: {remotejid}, pushName: {pushName}, metadata: {metadata}"
    )
    try:
        lead_data = LeadData(remotejid=remotejid)
        extracted_data = {"remotejid": remotejid}
        metadata = metadata or {}

        # --- Use metadata fields se disponíveis ---
        if metadata.get("name"):
            lead_data.nome_cliente = metadata["name"].capitalize()
            extracted_data["nome_cliente"] = lead_data.nome_cliente
        if metadata.get("cpf"):
            lead_data.cpf_cnpj = "".join(filter(str.isdigit, metadata["cpf"]))
            extracted_data["cpf_cnpj"] = lead_data.cpf_cnpj
        if metadata.get("birth_date"):
            lead_data.data_nascimento = metadata["birth_date"]
            extracted_data["data_nascimento"] = lead_data.data_nascimento
        if metadata.get("email"):
            lead_data.email = metadata["email"]
            extracted_data["email"] = lead_data.email
        if metadata.get("gender"):
            extracted_data["gender"] = metadata["gender"].upper()
        if metadata.get("doctor_name"):
            lead_data.medico = metadata["doctor_name"]
            extracted_data["medico"] = lead_data.medico
        if metadata.get("appointment_datetime"):
            # ✅ unificado: usar appointment_datetime
            try:
                s = str(metadata["appointment_datetime"]).strip().replace("Z", "+00:00")
                lead_data.appointment_datetime = datetime.fromisoformat(s)
                extracted_data["appointment_datetime"] = lead_data.appointment_datetime.isoformat()
            except Exception:
                lead_data.appointment_datetime = None
        if metadata.get("especialidade"):
            espec = metadata["especialidade"].lower()
            lead_data.consulta_type = "otorrino" if "otorrino" in espec else "fonoaudiologia"
            extracted_data["consulta_type"] = lead_data.consulta_type

        # --- Regex patterns para campos estruturados ---
        patterns = {
            "email": r"[\w\.-]+@[\w\.-]+\.\w+",
            "cep": r"\d{5}-?\d{3}",
            "data_nascimento": r"\b(\d{2}/\d{2}/\d{4})\b",
            "cpf_cnpj": r"\b(\d{3}\.\d{3}\.\d{3}-\d{2}|\d{11})\b",
        }

        for field, pattern in patterns.items():
            if field not in extracted_data:
                match = re.search(pattern, message, re.IGNORECASE)
                if match:
                    value = match.group(0)
                    if field == "cpf_cnpj":
                        value = "".join(filter(str.isdigit, value))
                    extracted_data[field] = value
                    setattr(lead_data, field, value)

        # --- Nome do cliente ---
        if not lead_data.nome_cliente:
            name_match = re.search(r"nome:\s*([^\n,]+)", message, re.IGNORECASE)
            if name_match:
                lead_data.nome_cliente = name_match.group(1).strip().capitalize()
                extracted_data["nome_cliente"] = lead_data.nome_cliente
            elif "," in message:
                parts = [part.strip() for part in message.split(",")]
                if parts and parts[0]:
                    lead_data.nome_cliente = parts[0].capitalize()
                    extracted_data["nome_cliente"] = lead_data.nome_cliente
            elif pushName:
                lead_data.nome_cliente = pushName
                extracted_data["nome_cliente"] = pushName

        # --- idioma padrão ---
        lead_data.idioma = "português"
        extracted_data["idioma"] = "português"

        # --- Último contato ---
        extracted_data["ult_contato"] = datetime.now().isoformat()
        lead_data.ult_contato = extracted_data["ult_contato"]

        # --- Persistência no Supabase ---
        await upsert_lead(remotejid, lead_data)
        logger.info(f"[{remotejid}] Extracted lead info: {extracted_data}")
        return json.dumps(extracted_data)
    except Exception as e:
        logger.error(f"[{remotejid}] Erro ao extrair informações do lead: {str(e)}")
        return json.dumps({"error": f"Erro ao extrair informações: {str(e)}"})