# test/conftest.py
"""
Configuração global de testes para o projeto Multitask

Este arquivo centraliza fixtures compartilhadas e configurações de teste,
seguindo as melhores práticas de organização de testes.
"""

import pytest
import asyncio
import os
from typing import Generator, Dict, Any
from unittest.mock import AsyncMock, patch

# Configuração do event loop para testes assíncronos
@pytest.fixture(scope="session")
def event_loop() -> Generator:
    """
    Cria um event loop para toda a sessão de testes.
    Necessário para testes assíncronos que compartilham recursos.
    """
    policy = asyncio.get_event_loop_policy()
    loop = policy.new_event_loop()
    yield loop
    loop.close()


@pytest.fixture(scope="session", autouse=True)
def setup_test_environment():
    """
    Configuração automática do ambiente de teste.
    Define variáveis de ambiente necessárias para os testes.
    """
    # Variáveis de ambiente para testes
    test_env_vars = {
        "SUPABASE_URL": "https://test-supabase-url.supabase.co",
        "SUPABASE_KEY": "test-supabase-key-123456789",
        "SUPABASE_JWT_SECRET": "test-jwt-secret-123456789",
        "OPENAI_API_KEY": "test-openai-key-123456789",
        "EVOLUTION_API_URL": "https://test-evolution-api.com",
        "EVOLUTION_ADMIN_API_KEY": "test-evolution-admin-key",
        "WEBHOOK_URL": "https://test-webhook-url.com/webhook",
        "WEBHOOK_AUTH_TOKEN": "test-webhook-auth-token",
        "ASAAS_API_KEY": "test-asaas-api-key",
        "KLINGO_API_KEY": "test-klingo-api-key",
        "ENVIRONMENT": "test"
    }
    
    # Definir variáveis de ambiente para testes
    for key, value in test_env_vars.items():
        os.environ[key] = value
    
    yield
    
    # Cleanup: remover variáveis de teste
    for key in test_env_vars.keys():
        if key in os.environ:
            del os.environ[key]


@pytest.fixture
def mock_supabase_client():
    """
    Mock do cliente Supabase para testes.
    Simula operações de banco de dados sem conectar ao Supabase real.
    """
    mock_client = AsyncMock()
    
    # Mock das operações de tabela
    mock_table = AsyncMock()
    mock_client.table.return_value = mock_table
    
    # Mock das operações de query
    mock_table.select.return_value = mock_table
    mock_table.insert.return_value = mock_table
    mock_table.update.return_value = mock_table
    mock_table.upsert.return_value = mock_table
    mock_table.delete.return_value = mock_table
    mock_table.eq.return_value = mock_table
    mock_table.neq.return_value = mock_table
    mock_table.gt.return_value = mock_table
    mock_table.gte.return_value = mock_table
    mock_table.lt.return_value = mock_table
    mock_table.lte.return_value = mock_table
    mock_table.single.return_value = mock_table
    
    # Mock da execução
    mock_table.execute.return_value = AsyncMock(data=[])
    
    # Mock das operações RPC
    mock_rpc = AsyncMock()
    mock_rpc.execute.return_value = AsyncMock(data={"success": True})
    mock_client.rpc.return_value = mock_rpc
    
    return mock_client


@pytest.fixture
def mock_openai_client():
    """
    Mock do cliente OpenAI para testes.
    Simula operações de IA sem fazer chamadas reais para a API.
    """
    mock_client = AsyncMock()
    
    # Mock das operações de threads
    mock_thread = AsyncMock()
    mock_thread.id = "test-thread-123"
    mock_client.beta.threads.create.return_value = mock_thread
    
    # Mock das operações de mensagens
    mock_client.beta.threads.messages.create = AsyncMock()
    mock_client.beta.threads.messages.list.return_value = AsyncMock(data=[])
    
    # Mock das operações de assistants
    mock_run = AsyncMock()
    mock_run.id = "test-run-123"
    mock_run.status = "completed"
    mock_client.beta.threads.runs.create.return_value = mock_run
    mock_client.beta.threads.runs.retrieve.return_value = mock_run
    
    return mock_client


@pytest.fixture
def sample_clinic_config() -> Dict[str, Any]:
    """
    Configuração de clínica de exemplo para testes.
    """
    return {
        "clinic_id": "test-clinic-123",
        "name": "Clínica de Testes",
        "assistant_name": "Ana Assistente",
        "address": "Rua dos Testes, 123, São Paulo - SP, 01234-567",
        "support_phone": "+5511999999999",
        "recommendations": "Chegue 15 minutos antes da consulta. Traga documento com foto.",
        "asaas_enabled": True,
        "klingo_enabled": True,
        "prompts": {
            "triage_agent": {
                "enabled": True,
                "prompt": "Você é Ana, atendente da Clínica de Testes"
            },
            "scheduling_agent": {
                "enabled": True,
                "prompt": "Você é o agente de agendamento"
            },
            "payment_agent": {
                "enabled": True,
                "prompt": "Você é o agente de pagamento"
            },
            "reminder_agent": {
                "enabled": True,
                "prompt": "Você é o agente de lembretes"
            },
            "initial_message": {
                "enabled": True,
                "prompt": "Bem-vindo(a) à {clinic_name}! Como posso ajudar?"
            },
            "offered_services": {
                "enabled": True,
                "prompt": "Oferecemos: {service_list}"
            }
        }
    }


@pytest.fixture
def sample_patient_data() -> Dict[str, Any]:
    """
    Dados de paciente de exemplo para testes.
    """
    return {
        "remotejid": "5511999999999@s.whatsapp.net",
        "phone": "11999999999",
        "phone_formatted": "+55 11 99999-9999",
        "push_name": "João Silva",
        "nome_completo": "João Silva Santos",
        "data_nascimento": "1990-05-15",
        "cpf": "12345678901",
        "sexo": "M",
        "email": "joao.silva@email.com"
    }


@pytest.fixture
def sample_appointment_data() -> Dict[str, Any]:
    """
    Dados de agendamento de exemplo para testes.
    """
    from datetime import datetime, timedelta
    
    tomorrow = datetime.now() + timedelta(days=1)
    return {
        "especialidade": "Cardiologia",
        "cbos": "225142",
        "doctor_id": "12345",
        "doctor_name": "Dr. Carlos Cardio",
        "doctor_number": "67890",
        "selected_date": tomorrow.strftime("%Y-%m-%d"),
        "selected_time": "14:30",
        "slot_id": f"{tomorrow.strftime('%Y-%m-%d')}|12345|67890|1|14:30",
        "id_consulta": 1,
        "id_convenio": 1,
        "appointment_datetime": f"{tomorrow.strftime('%Y-%m-%d')} 14:30"
    }


@pytest.fixture
def webhook_payload_template() -> Dict[str, Any]:
    """
    Template de payload do webhook para testes.
    """
    return {
        "sender": "5511999999999@s.whatsapp.net",
        "data": {
            "key": {
                "remoteJid": "5511999999999@s.whatsapp.net",
                "id": "test-message-id-123"
            },
            "pushName": "João Silva",
            "message": {
                "conversation": ""  # Será preenchido em cada teste
            }
        }
    }


@pytest.fixture
def mock_klingo_responses():
    """
    Respostas mock das APIs do Klingo para testes.
    """
    import json
    
    return {
        "specialties": json.dumps([
            {"nome": "Cardiologia", "cbos": "225142"},
            {"nome": "Dermatologia", "cbos": "225165"},
            {"nome": "Ortopedia", "cbos": "225270"}
        ]),
        "convenios": json.dumps([
            {"id": 1, "nome": "Particular"},
            {"id": 2, "nome": "Unimed"},
            {"id": 3, "nome": "Bradesco Saúde"}
        ]),
        "consultas": json.dumps([
            {"id": 1, "nome": "Consulta Médica"},
            {"id": 2, "nome": "Retorno"},
            {"id": 3, "nome": "Exame"}
        ]),
        "schedule": json.dumps([
            {
                "profissional_id": "12345",
                "nome_profissional": "Dr. Carlos Cardio",
                "numero_profissional": "67890",
                "data": "2025-01-15",
                "horario": "14:30",
                "disponivel": True
            }
        ]),
        "identify_patient": json.dumps({
            "success": True,
            "patient_id": "test-patient-123",
            "access_token": "test-token-456",
            "name": "João Silva Santos"
        }),
        "register_patient": json.dumps({
            "success": True,
            "register_id": "test-register-789",
            "patient_name": "João Silva Santos"
        }),
        "book_appointment": json.dumps({
            "success": True,
            "appointment_id": "test-appointment-456",
            "message": "Consulta agendada com sucesso"
        })
    }


@pytest.fixture
def mock_asaas_responses():
    """
    Respostas mock das APIs do Asaas para testes.
    """
    import json
    
    return {
        "get_customer": json.dumps({
            "data": [{"id": "test-customer-123", "name": "João Silva Santos"}]
        }),
        "create_customer": json.dumps({
            "id": "test-customer-456",
            "name": "João Silva Santos",
            "cpfCnpj": "12345678901"
        }),
        "create_payment": json.dumps({
            "id": "test-payment-789",
            "invoiceUrl": "https://test-payment-link.com/123",
            "status": "PENDING",
            "value": 150.00
        })
    }


@pytest.fixture(autouse=True)
def mock_external_apis(mock_klingo_responses, mock_asaas_responses):
    """
    Mock automático de todas as APIs externas para isolamento dos testes.
    """
    with patch.multiple(
        'tools.klingo_tools',
        fetch_klingo_specialties=AsyncMock(return_value=mock_klingo_responses["specialties"]),
        fetch_klingo_convenios=AsyncMock(return_value=mock_klingo_responses["convenios"]),
        fetch_klingo_consultas=AsyncMock(return_value=mock_klingo_responses["consultas"]),
        fetch_klingo_schedule=AsyncMock(return_value=mock_klingo_responses["schedule"]),
        identify_klingo_patient=AsyncMock(return_value=mock_klingo_responses["identify_patient"]),
        register_klingo_patient=AsyncMock(return_value=mock_klingo_responses["register_patient"]),
        login_klingo_patient=AsyncMock(return_value=mock_klingo_responses["identify_patient"]),
        book_klingo_appointment=AsyncMock(return_value=mock_klingo_responses["book_appointment"]),
        fetch_procedure_price=AsyncMock(return_value="150.00")
    ):
        with patch.multiple(
            'tools.asaas_tools',
            get_customer_by_cpf=AsyncMock(return_value=mock_asaas_responses["get_customer"]),
            create_customer=AsyncMock(return_value=mock_asaas_responses["create_customer"]),
            create_payment_link=AsyncMock(return_value=mock_asaas_responses["create_payment"])
        ):
            with patch('tools.whatsapp_tools.send_whatsapp_message', new=AsyncMock(return_value=True)):
                with patch('tools.whatsapp_tools.send_whatsapp_audio', new=AsyncMock(return_value=True)):
                    with patch('tools.whatsapp_tools.send_whatsapp_image', new=AsyncMock(return_value=True)):
                        with patch('tools.audio_tools.text_to_speech', new=AsyncMock(return_value="/tmp/test_audio.mp3")):
                            with patch('tools.image_tools.analyze_image', new=AsyncMock(return_value='{"is_medical_document": false, "details": "Imagem não médica"}')):
                                yield


# Configurações específicas do pytest

def pytest_configure(config):
    """
    Configuração do pytest executada antes dos testes.
    """
    # Adicionar marcadores customizados
    config.addinivalue_line(
        "markers", 
        "slow: marca testes que são lentos para executar"
    )
    config.addinivalue_line(
        "markers", 
        "integration: marca testes de integração"
    )
    config.addinivalue_line(
        "markers", 
        "unit: marca testes unitários"
    )
    config.addinivalue_line(
        "markers", 
        "e2e: marca testes end-to-end"
    )


def pytest_collection_modifyitems(config, items):
    """
    Modifica a coleção de testes antes da execução.
    Adiciona marcadores baseados no nome do arquivo/função.
    """
    for item in items:
        # Adicionar marcador baseado no nome do arquivo
        if "test_e2e" in item.nodeid:
            item.add_marker(pytest.mark.e2e)
        elif "test_integration" in item.nodeid:
            item.add_marker(pytest.mark.integration)
        elif "test_unit" in item.nodeid:
            item.add_marker(pytest.mark.unit)
        
        # Adicionar marcador para testes lentos
        if "slow" in item.name or "e2e" in item.name:
            item.add_marker(pytest.mark.slow)
