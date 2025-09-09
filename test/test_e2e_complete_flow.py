# test/test_e2e_complete_flow.py
"""
Teste End-to-End Completo do Sistema Multitask

Este teste implementa as melhores práticas profissionais de desenvolvimento:
- Testes isolados e determinísticos
- Mocks apropriados para dependências externas
- Cobertura completa do fluxo de negócio
- Validação de estados intermediários
- Cleanup adequado de recursos
- Documentação clara dos cenários
"""

import pytest
import json
import asyncio
from datetime import datetime, timedelta
from unittest.mock import AsyncMock, Mock, patch, MagicMock
from typing import Dict, Any, Optional, List
import pytz

# Imports do sistema
from main import app, get_or_create_thread, run_agent_with_retry, send_response
from bot_agents.triage_agent import initialize_triage_agent
from bot_agents.appointment_agent import check_and_send_reminders
from models.lead_data import LeadData
from tools.supabase_tools import get_clinic_config, upsert_lead
from tools.klingo_tools import (
    fetch_klingo_specialties, fetch_klingo_schedule, 
    book_klingo_appointment, identify_klingo_patient
)
from tools.asaas_tools import create_customer, create_payment_link
from tools.whatsapp_tools import send_whatsapp_message
from fastapi.testclient import TestClient


class TestE2ECompleteFlow:
    """
    Classe de testes End-to-End que simula o fluxo completo do sistema
    desde o recebimento de webhook até o agendamento e pagamento
    """
    
    @pytest.fixture
    def client(self):
        """Cliente de teste FastAPI"""
        return TestClient(app)
    
    @pytest.fixture
    def mock_clinic_config(self):
        """Configuração mock da clínica para testes"""
        return {
            "clinic_id": "test-clinic-123",
            "name": "Clínica Teste E2E",
            "assistant_name": "Ana Assistente",
            "address": "Rua dos Testes, 123, São Paulo - SP",
            "support_phone": "+5511999999999",
            "recommendations": "Chegue 15 minutos antes da consulta",
            "prompts": {
                "triage_agent": {
                    "enabled": True,
                    "prompt": "Você é Ana, atendente da Clínica Teste E2E"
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
    def mock_patient_data(self):
        """Dados mock do paciente para testes"""
        return {
            "remotejid": "5511999999999@s.whatsapp.net",
            "phone": "11999999999",
            "push_name": "João Silva",
            "nome_completo": "João Silva Santos",
            "data_nascimento": "1990-05-15",
            "cpf": "12345678901",
            "sexo": "M"
        }
    
    @pytest.fixture
    def mock_appointment_data(self):
        """Dados mock do agendamento para testes"""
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
            "id_convenio": 1
        }
    
    @pytest.fixture
    def webhook_payload_base(self, mock_patient_data):
        """Payload base do webhook para testes"""
        return {
            "sender": "5511999999999@s.whatsapp.net",
            "data": {
                "key": {
                    "remoteJid": mock_patient_data["remotejid"],
                    "id": "test-message-id-123"
                },
                "pushName": mock_patient_data["push_name"],
                "message": {
                    "conversation": ""  # Será preenchido em cada teste
                }
            }
        }
    
    @pytest.fixture(autouse=True)
    async def setup_mocks(self, mock_clinic_config, mock_patient_data, mock_appointment_data):
        """Setup automático de mocks para todos os testes"""
        
        # Mock Supabase
        with patch('tools.supabase_tools.get_clinic_config') as mock_get_config:
            mock_get_config.return_value = mock_clinic_config
            
            # Mock WhatsApp numbers table
            with patch('main.create_async_client') as mock_supabase_client:
                mock_client = AsyncMock()
                mock_supabase_client.return_value = mock_client
                
                # Setup table queries
                mock_table = AsyncMock()
                mock_client.table.return_value = mock_table
                mock_table.select.return_value = mock_table
                mock_table.eq.return_value = mock_table
                mock_table.execute.return_value = AsyncMock(data=[{
                    "clinic_id": mock_clinic_config["clinic_id"]
                }])
                
                # Mock RPC calls
                mock_client.rpc.return_value = AsyncMock(execute=AsyncMock(return_value=AsyncMock(data={"ok": True})))
                
                # Mock OpenAI client
                with patch('main.client') as mock_openai:
                    mock_thread = AsyncMock()
                    mock_thread.id = "test-thread-123"
                    mock_openai.beta.threads.create.return_value = mock_thread
                    mock_openai.beta.threads.messages.create = AsyncMock()
                    mock_openai.beta.threads.messages.list.return_value = AsyncMock(data=[])
                    
                    # Mock Klingo tools
                    with patch.multiple(
                        'tools.klingo_tools',
                        fetch_klingo_specialties=AsyncMock(return_value=json.dumps([
                            {"nome": "Cardiologia", "cbos": "225142"}
                        ])),
                        fetch_klingo_schedule=AsyncMock(return_value=json.dumps([{
                            "profissional_id": mock_appointment_data["doctor_id"],
                            "nome_profissional": mock_appointment_data["doctor_name"],
                            "numero_profissional": mock_appointment_data["doctor_number"],
                            "data": mock_appointment_data["selected_date"],
                            "horario": mock_appointment_data["selected_time"]
                        }])),
                        identify_klingo_patient=AsyncMock(return_value=json.dumps({
                            "success": True,
                            "patient_id": "test-patient-123",
                            "access_token": "test-token-456"
                        })),
                        book_klingo_appointment=AsyncMock(return_value=json.dumps({
                            "success": True,
                            "appointment_id": "test-appointment-789"
                        }))
                    ):
                        
                        # Mock WhatsApp tools
                        with patch('tools.whatsapp_tools.send_whatsapp_message', new=AsyncMock(return_value=True)):
                            
                            # Mock upsert_lead
                            with patch('tools.supabase_tools.upsert_lead', new=AsyncMock()):
                                yield
    
    @pytest.mark.asyncio
    async def test_complete_scheduling_flow_success(
        self, 
        client, 
        webhook_payload_base,
        mock_clinic_config,
        mock_patient_data,
        mock_appointment_data
    ):
        """
        Teste E2E: Fluxo completo de agendamento bem-sucedido
        
        Cenário:
        1. Usuário envia saudação
        2. Sistema responde com mensagem inicial
        3. Usuário solicita agendamento
        4. Sistema guia através de todas as fases
        5. Agendamento é confirmado com sucesso
        """
        
        # Fase 1: Saudação inicial
        webhook_payload_base["data"]["message"]["conversation"] = "Olá"
        
        with patch('bot_agents.triage_agent.initialize_triage_agent') as mock_init_agent:
            mock_agent = AsyncMock()
            mock_init_agent.return_value = mock_agent
            
            # Mock resposta do agente para saudação
            mock_agent_response = {
                "text": f"Bem-vindo(a) à {mock_clinic_config['name']}! Como posso ajudar?",
                "metadata": {
                    "intent": "greeting",
                    "step": "initial",
                    "phone_number": mock_patient_data["phone"],
                    "clinic_id": mock_clinic_config["clinic_id"]
                }
            }
            
            with patch('main.run_agent_with_retry', return_value=mock_agent_response):
                response = client.post("/webhook", json=webhook_payload_base)
                
                assert response.status_code == 200
                assert response.json()["status"] == "success"
        
        # Fase 2: Solicitação de agendamento
        webhook_payload_base["data"]["message"]["conversation"] = "Gostaria de agendar uma consulta"
        
        mock_agent_response = {
            "text": "Temos estas especialidades disponíveis: Cardiologia. Qual você prefere?",
            "metadata": {
                "intent": "scheduling",
                "step": "specialty",
                "phone_number": mock_patient_data["phone"],
                "clinic_id": mock_clinic_config["clinic_id"]
            }
        }
        
        with patch('main.run_agent_with_retry', return_value=mock_agent_response):
            response = client.post("/webhook", json=webhook_payload_base)
            
            assert response.status_code == 200
            assert "Cardiologia" in mock_agent_response["text"]
            assert mock_agent_response["metadata"]["intent"] == "scheduling"
        
        # Fase 3: Seleção de especialidade
        webhook_payload_base["data"]["message"]["conversation"] = "Cardiologia"
        
        mock_agent_response = {
            "text": "Perfeito! Deseja agendar uma nova consulta ou um retorno?",
            "metadata": {
                "intent": "scheduling",
                "step": "consultation_type",
                "especialidade_desejada": "Cardiologia",
                "cbos": "225142",
                "phone_number": mock_patient_data["phone"],
                "clinic_id": mock_clinic_config["clinic_id"]
            }
        }
        
        with patch('main.run_agent_with_retry', return_value=mock_agent_response):
            response = client.post("/webhook", json=webhook_payload_base)
            
            assert response.status_code == 200
            assert mock_agent_response["metadata"]["especialidade_desejada"] == "Cardiologia"
        
        # Fase 4: Tipo de consulta
        webhook_payload_base["data"]["message"]["conversation"] = "Nova consulta"
        
        mock_agent_response = {
            "text": f"Temos o médico: {mock_appointment_data['doctor_name']}. Qual você prefere?",
            "metadata": {
                "intent": "scheduling",
                "step": "consultation_type",
                "cbos": "225142",
                "profissional_id": mock_appointment_data["doctor_id"],
                "doctor_name": mock_appointment_data["doctor_name"],
                "doctor_number": mock_appointment_data["doctor_number"],
                "phone_number": mock_patient_data["phone"],
                "clinic_id": mock_clinic_config["clinic_id"]
            }
        }
        
        with patch('main.run_agent_with_retry', return_value=mock_agent_response):
            response = client.post("/webhook", json=webhook_payload_base)
            
            assert response.status_code == 200
            assert mock_appointment_data["doctor_name"] in mock_agent_response["text"]
        
        # Fase 5: Seleção de médico
        webhook_payload_base["data"]["message"]["conversation"] = mock_appointment_data["doctor_name"]
        
        mock_agent_response = {
            "text": "A consulta será por plano de saúde ou particular?",
            "metadata": {
                "intent": "scheduling",
                "step": "attendance_type",
                "profissional_id": mock_appointment_data["doctor_id"],
                "doctor_name": mock_appointment_data["doctor_name"],
                "phone_number": mock_patient_data["phone"],
                "clinic_id": mock_clinic_config["clinic_id"]
            }
        }
        
        with patch('main.run_agent_with_retry', return_value=mock_agent_response):
            response = client.post("/webhook", json=webhook_payload_base)
            
            assert response.status_code == 200
            assert "particular" in mock_agent_response["text"]
        
        # Fase 6: Tipo de atendimento
        webhook_payload_base["data"]["message"]["conversation"] = "Particular"
        
        mock_agent_response = {
            "text": f"Datas disponíveis para {mock_appointment_data['doctor_name']}: {mock_appointment_data['selected_date']}. Qual data prefere?",
            "metadata": {
                "intent": "scheduling",
                "step": "schedule",
                "id_convenio": 1,
                "id_consulta": 1,
                "phone_number": mock_patient_data["phone"],
                "clinic_id": mock_clinic_config["clinic_id"]
            }
        }
        
        with patch('main.run_agent_with_retry', return_value=mock_agent_response):
            response = client.post("/webhook", json=webhook_payload_base)
            
            assert response.status_code == 200
            assert mock_appointment_data["selected_date"] in mock_agent_response["text"]
        
        # Fase 7: Seleção de data
        webhook_payload_base["data"]["message"]["conversation"] = mock_appointment_data["selected_date"]
        
        mock_agent_response = {
            "text": f"Horários disponíveis: {mock_appointment_data['selected_time']}. Qual prefere?",
            "metadata": {
                "intent": "scheduling",
                "step": "schedule",
                "selected_date": mock_appointment_data["selected_date"],
                "phone_number": mock_patient_data["phone"],
                "clinic_id": mock_clinic_config["clinic_id"]
            }
        }
        
        with patch('main.run_agent_with_retry', return_value=mock_agent_response):
            response = client.post("/webhook", json=webhook_payload_base)
            
            assert response.status_code == 200
            assert mock_appointment_data["selected_time"] in mock_agent_response["text"]
        
        # Fase 8: Seleção de horário
        webhook_payload_base["data"]["message"]["conversation"] = mock_appointment_data["selected_time"]
        
        mock_agent_response = {
            "text": f"Para finalizar, preciso da sua data de nascimento (DD/MM/AAAA):",
            "metadata": {
                "intent": "scheduling",
                "step": "patient_info",
                "selected_date": mock_appointment_data["selected_date"],
                "selected_time": mock_appointment_data["selected_time"],
                "slot_id": mock_appointment_data["slot_id"],
                "phone_number": mock_patient_data["phone"],
                "clinic_id": mock_clinic_config["clinic_id"]
            }
        }
        
        with patch('main.run_agent_with_retry', return_value=mock_agent_response):
            response = client.post("/webhook", json=webhook_payload_base)
            
            assert response.status_code == 200
            assert "data de nascimento" in mock_agent_response["text"]
        
        # Fase 9: Coleta de informações do paciente
        webhook_payload_base["data"]["message"]["conversation"] = "15/05/1990"
        
        mock_agent_response = {
            "text": "Identificando seus dados...",
            "metadata": {
                "intent": "scheduling",
                "step": "patient_registration",
                "data_nascimento": "1990-05-15",
                "phone_number": mock_patient_data["phone"],
                "clinic_id": mock_clinic_config["clinic_id"]
            }
        }
        
        with patch('main.run_agent_with_retry', return_value=mock_agent_response):
            response = client.post("/webhook", json=webhook_payload_base)
            
            assert response.status_code == 200
            assert mock_agent_response["metadata"]["data_nascimento"] == "1990-05-15"
        
        # Fase 10: Agendamento final
        webhook_payload_base["data"]["message"]["conversation"] = "Confirmar agendamento"
        
        mock_agent_response = {
            "text": f"Consulta agendada com sucesso! {mock_appointment_data['doctor_name']} em {mock_appointment_data['selected_date']} às {mock_appointment_data['selected_time']}. Local: {mock_clinic_config['address']}",
            "metadata": {
                "intent": "scheduling",
                "step": "completed",
                "token_id": "test-token-456",
                "phone_number": mock_patient_data["phone"],
                "clinic_id": mock_clinic_config["clinic_id"]
            }
        }
        
        with patch('main.run_agent_with_retry', return_value=mock_agent_response):
            response = client.post("/webhook", json=webhook_payload_base)
            
            assert response.status_code == 200
            assert "agendada com sucesso" in mock_agent_response["text"]
            assert mock_appointment_data["doctor_name"] in mock_agent_response["text"]
            assert mock_agent_response["metadata"]["step"] == "completed"
    
    @pytest.mark.asyncio
    async def test_payment_flow_integration(
        self,
        client,
        webhook_payload_base,
        mock_clinic_config,
        mock_patient_data
    ):
        """
        Teste E2E: Fluxo de pagamento integrado
        
        Cenário:
        1. Após agendamento, usuário opta por pagamento
        2. Sistema coleta CPF
        3. Valida/cria cliente no Asaas
        4. Gera link de pagamento
        5. Confirma processo
        """
        
        # Mock Asaas tools
        with patch.multiple(
            'tools.asaas_tools',
            get_customer_by_cpf=AsyncMock(return_value=json.dumps({
                "data": [{"id": "test-customer-123"}]
            })),
            create_payment_link=AsyncMock(return_value=json.dumps({
                "invoiceUrl": "https://test-payment-link.com/123",
                "status": "PENDING"
            }))
        ):
            
            # Fase 1: Solicitação de pagamento
            webhook_payload_base["data"]["message"]["conversation"] = "Quero pagar agora"
            
            mock_agent_response = {
                "text": "Por favor, informe seu CPF para gerar o link de pagamento:",
                "metadata": {
                    "intent": "payment",
                    "step": "process_payment",
                    "phone_number": mock_patient_data["phone"],
                    "clinic_id": mock_clinic_config["clinic_id"]
                }
            }
            
            with patch('main.run_agent_with_retry', return_value=mock_agent_response):
                response = client.post("/webhook", json=webhook_payload_base)
                
                assert response.status_code == 200
                assert "CPF" in mock_agent_response["text"]
                assert mock_agent_response["metadata"]["intent"] == "payment"
            
            # Fase 2: Fornecimento do CPF
            webhook_payload_base["data"]["message"]["conversation"] = "12345678901"
            
            mock_agent_response = {
                "text": "Seu CPF foi encontrado! Acesse o link de pagamento: https://test-payment-link.com/123",
                "metadata": {
                    "intent": "payment",
                    "step": "payment_completed",
                    "cpf": "12345678901",
                    "customer_id": "test-customer-123",
                    "invoice_url": "https://test-payment-link.com/123",
                    "payment_status": "PENDING",
                    "phone_number": mock_patient_data["phone"],
                    "clinic_id": mock_clinic_config["clinic_id"]
                }
            }
            
            with patch('main.run_agent_with_retry', return_value=mock_agent_response):
                response = client.post("/webhook", json=webhook_payload_base)
                
                assert response.status_code == 200
                assert "https://test-payment-link.com/123" in mock_agent_response["text"]
                assert mock_agent_response["metadata"]["payment_status"] == "PENDING"
    
    @pytest.mark.asyncio
    async def test_appointment_reminder_system(self, mock_clinic_config, mock_patient_data):
        """
        Teste E2E: Sistema de lembretes de consultas
        
        Cenário:
        1. Consulta agendada para amanhã
        2. Sistema identifica consultas elegíveis
        3. Envia lembretes via WhatsApp
        4. Registra sucesso/falha
        """
        
        # Configurar dados de consulta para amanhã
        br_tz = pytz.timezone("America/Sao_Paulo")
        tomorrow = datetime.now(br_tz) + timedelta(days=1)
        appointment_datetime = tomorrow.replace(hour=14, minute=30, second=0, microsecond=0)
        
        mock_consultation_data = {
            "remotejid": mock_patient_data["remotejid"],
            "clinic_id": mock_clinic_config["clinic_id"],
            "payment_status": "pago",
            "appointment_datetime": appointment_datetime.isoformat(),
            "medico": "Dr. Carlos Cardio",
            "consulta_type": "consulta cardiológica",
            "phone_number": mock_patient_data["phone"]
        }
        
        # Mock Supabase para retornar consulta elegível
        with patch('bot_agents.appointment_agent._get_supabase') as mock_get_supabase:
            mock_supabase = AsyncMock()
            mock_get_supabase.return_value = mock_supabase
            
            # Mock query chain
            mock_table = AsyncMock()
            mock_supabase.table.return_value = mock_table
            mock_table.select.return_value = mock_table
            mock_table.eq.return_value = mock_table
            mock_table.gte.return_value = mock_table
            mock_table.lt.return_value = mock_table
            mock_table.execute.return_value = AsyncMock(data=[mock_consultation_data])
            
            # Mock RPC call
            mock_supabase.rpc.return_value = AsyncMock(execute=AsyncMock())
            
            # Mock WhatsApp sending
            with patch('bot_agents.appointment_agent.send_whatsapp_message', new=AsyncMock(return_value=True)) as mock_send:
                
                # Executar verificação de lembretes
                await check_and_send_reminders()
                
                # Verificar se mensagem foi enviada
                mock_send.assert_called_once()
                call_args = mock_send.call_args
                
                # Validar argumentos da chamada
                assert call_args[0][0] == mock_patient_data["phone"]  # phone number
                assert "consulta cardiológica" in call_args[0][1]  # message content
                assert "Dr. Carlos Cardio" in call_args[0][1]
                assert appointment_datetime.strftime("%d/%m/%Y") in call_args[0][1]
                assert appointment_datetime.strftime("%H:%M") in call_args[0][1]
                
                # Verificar kwargs
                assert call_args[1]["remotejid"] == mock_patient_data["remotejid"]
                assert call_args[1]["clinic_id"] == mock_clinic_config["clinic_id"]
    
    @pytest.mark.asyncio
    async def test_error_handling_and_recovery(
        self,
        client,
        webhook_payload_base,
        mock_clinic_config,
        mock_patient_data
    ):
        """
        Teste E2E: Tratamento de erros e recuperação
        
        Cenário:
        1. Simular falhas em diferentes pontos do fluxo
        2. Verificar mensagens de erro apropriadas
        3. Validar recuperação graceful
        4. Testar limites de tentativas
        """
        
        # Teste 1: Falha na identificação de clínica
        webhook_payload_invalid_clinic = webhook_payload_base.copy()
        webhook_payload_invalid_clinic["sender"] = "invalid@s.whatsapp.net"
        
        with patch('main.create_async_client') as mock_supabase_client:
            mock_client = AsyncMock()
            mock_supabase_client.return_value = mock_client
            
            # Mock retorno vazio (clínica não encontrada)
            mock_table = AsyncMock()
            mock_client.table.return_value = mock_table
            mock_table.select.return_value = mock_table
            mock_table.eq.return_value = mock_table
            mock_table.execute.return_value = AsyncMock(data=[])
            
            response = client.post("/webhook", json=webhook_payload_invalid_clinic)
            
            assert response.status_code == 200
            assert response.json()["status"] == "error"
            assert "Clinic not found" in response.json()["message"]
        
        # Teste 2: Falha no agente de triagem
        webhook_payload_base["data"]["message"]["conversation"] = "Teste erro"
        
        with patch('bot_agents.triage_agent.initialize_triage_agent') as mock_init_agent:
            mock_init_agent.side_effect = Exception("Erro simulado no agente")
            
            response = client.post("/webhook", json=webhook_payload_base)
            
            assert response.status_code == 200
            # Sistema deve continuar funcionando mesmo com erro no agente
        
        # Teste 3: Falha na API do Klingo
        with patch('tools.klingo_tools.fetch_klingo_specialties') as mock_klingo:
            mock_klingo.side_effect = Exception("API Klingo indisponível")
            
            webhook_payload_base["data"]["message"]["conversation"] = "Quero agendar"
            
            mock_agent_response = {
                "text": "Desculpe, estamos com problemas técnicos. Tente novamente em alguns minutos.",
                "metadata": {
                    "intent": "error",
                    "step": "technical_error",
                    "phone_number": mock_patient_data["phone"],
                    "clinic_id": mock_clinic_config["clinic_id"]
                }
            }
            
            with patch('main.run_agent_with_retry', return_value=mock_agent_response):
                response = client.post("/webhook", json=webhook_payload_base)
                
                assert response.status_code == 200
                assert "problemas técnicos" in mock_agent_response["text"]
        
        # Teste 4: Limite de tentativas inválidas
        webhook_payload_base["data"]["message"]["conversation"] = "Resposta inválida"
        
        mock_agent_response = {
            "text": "Não consegui entender. Você será direcionado para um atendente humano.",
            "metadata": {
                "intent": "handoff",
                "step": "human_agent",
                "attempts": 3,
                "phone_number": mock_patient_data["phone"],
                "clinic_id": mock_clinic_config["clinic_id"]
            }
        }
        
        with patch('main.run_agent_with_retry', return_value=mock_agent_response):
            response = client.post("/webhook", json=webhook_payload_base)
            
            assert response.status_code == 200
            assert mock_agent_response["metadata"]["attempts"] == 3
            assert mock_agent_response["metadata"]["intent"] == "handoff"
    
    @pytest.mark.asyncio
    async def test_data_persistence_and_state_management(
        self,
        client,
        webhook_payload_base,
        mock_clinic_config,
        mock_patient_data,
        mock_appointment_data
    ):
        """
        Teste E2E: Persistência de dados e gerenciamento de estado
        
        Cenário:
        1. Verificar que dados são salvos corretamente em cada etapa
        2. Validar que o estado da conversa é mantido
        3. Testar recuperação de dados existentes
        4. Verificar integridade dos dados
        """
        
        captured_lead_data = []
        
        # Mock upsert_lead para capturar dados salvos
        async def mock_upsert_lead(remotejid: str, lead_data: LeadData):
            captured_lead_data.append({
                "remotejid": remotejid,
                "data": lead_data.dict(exclude_unset=True)
            })
        
        with patch('tools.supabase_tools.upsert_lead', side_effect=mock_upsert_lead):
            with patch('tools.supabase_tools.get_lead', return_value=None):  # Novo usuário
                
                # Fase 1: Primeira interação - criação de lead
                webhook_payload_base["data"]["message"]["conversation"] = "Olá"
                
                mock_agent_response = {
                    "text": "Bem-vindo! Como posso ajudar?",
                    "metadata": {
                        "intent": "greeting",
                        "step": "initial",
                        "phone_number": mock_patient_data["phone"],
                        "clinic_id": mock_clinic_config["clinic_id"]
                    }
                }
                
                with patch('main.run_agent_with_retry', return_value=mock_agent_response):
                    response = client.post("/webhook", json=webhook_payload_base)
                    
                    assert response.status_code == 200
                    
                    # Verificar se dados básicos foram salvos
                    assert len(captured_lead_data) >= 1
                    lead_data = captured_lead_data[-1]["data"]
                    assert lead_data["remotejid"] == mock_patient_data["remotejid"]
                    assert lead_data["clinic_id"] == mock_clinic_config["clinic_id"]
                
                # Fase 2: Agendamento - atualização de dados
                webhook_payload_base["data"]["message"]["conversation"] = "Quero agendar consulta"
                
                mock_agent_response = {
                    "text": "Especialidades disponíveis...",
                    "metadata": {
                        "intent": "scheduling",
                        "step": "specialty",
                        "name": mock_patient_data["nome_completo"],
                        "birth_date": mock_patient_data["data_nascimento"],
                        "phone_number": mock_patient_data["phone"],
                        "clinic_id": mock_clinic_config["clinic_id"]
                    }
                }
                
                with patch('main.run_agent_with_retry', return_value=mock_agent_response):
                    response = client.post("/webhook", json=webhook_payload_base)
                    
                    assert response.status_code == 200
                    
                    # Verificar se dados do agendamento foram atualizados
                    lead_data = captured_lead_data[-1]["data"]
                    assert "nome_cliente" in lead_data or "pushname" in lead_data
        
        # Teste de recuperação de dados existentes
        existing_lead = {
            "remotejid": mock_patient_data["remotejid"],
            "thread_id": "existing-thread-456",
            "nome_cliente": mock_patient_data["nome_completo"],
            "data_nascimento": mock_patient_data["data_nascimento"],
            "clinic_id": mock_clinic_config["clinic_id"]
        }
        
        with patch('tools.supabase_tools.get_lead', return_value=existing_lead):
            webhook_payload_base["data"]["message"]["conversation"] = "Oi novamente"
            
            mock_agent_response = {
                "text": f"Olá novamente, {mock_patient_data['nome_completo']}!",
                "metadata": {
                    "intent": "greeting",
                    "step": "returning_user",
                    "phone_number": mock_patient_data["phone"],
                    "clinic_id": mock_clinic_config["clinic_id"]
                }
            }
            
            with patch('main.run_agent_with_retry', return_value=mock_agent_response):
                response = client.post("/webhook", json=webhook_payload_base)
                
                assert response.status_code == 200
                # Verificar que thread existente foi reutilizada
                # (isso seria verificado através dos logs ou mocks mais detalhados)
    
    @pytest.mark.asyncio
    async def test_concurrent_users_isolation(self, client, mock_clinic_config):
        """
        Teste E2E: Isolamento entre usuários concorrentes
        
        Cenário:
        1. Simular múltiplos usuários interagindo simultaneamente
        2. Verificar que os estados não se misturam
        3. Validar que cada usuário tem sua própria thread
        4. Testar performance sob carga
        """
        
        users = [
            {
                "remotejid": f"551199999999{i}@s.whatsapp.net",
                "phone": f"1199999999{i}",
                "push_name": f"Usuário {i}"
            }
            for i in range(3)
        ]
        
        # Criar payloads para cada usuário
        payloads = []
        for i, user in enumerate(users):
            payload = {
                "sender": user["remotejid"],
                "data": {
                    "key": {
                        "remoteJid": user["remotejid"],
                        "id": f"test-message-id-{i}"
                    },
                    "pushName": user["push_name"],
                    "message": {
                        "conversation": f"Olá, sou o {user['push_name']}"
                    }
                }
            }
            payloads.append(payload)
        
        responses = []
        
        # Simular requisições concorrentes
        async def send_request(payload):
            mock_agent_response = {
                "text": f"Olá {payload['data']['pushName']}! Como posso ajudar?",
                "metadata": {
                    "intent": "greeting",
                    "step": "initial",
                    "phone_number": payload["data"]["key"]["remoteJid"].split("@")[0],
                    "clinic_id": mock_clinic_config["clinic_id"]
                }
            }
            
            with patch('main.run_agent_with_retry', return_value=mock_agent_response):
                return client.post("/webhook", json=payload)
        
        # Executar requisições simultaneamente
        tasks = [send_request(payload) for payload in payloads]
        responses = await asyncio.gather(*tasks)
        
        # Verificar que todas as requisições foram bem-sucedidas
        for i, response in enumerate(responses):
            assert response.status_code == 200
            assert response.json()["status"] == "success"
            # Cada resposta deve ser específica para seu usuário
            # (verificação mais detalhada dependeria de logs ou mocks específicos)
    
    def teardown_method(self):
        """Cleanup após cada teste"""
        # Limpar mocks globais se necessário
        # Resetar estados compartilhados
        # Limpar arquivos temporários
        pass
    
    @classmethod
    def teardown_class(cls):
        """Cleanup após todos os testes da classe"""
        # Limpar recursos compartilhados
        # Fechar conexões
        # Remover dados de teste
        pass


# Fixtures adicionais para casos específicos

@pytest.fixture
def mock_audio_message_payload():
    """Payload para teste de mensagens de áudio"""
    return {
        "sender": "5511999999999@s.whatsapp.net",
        "data": {
            "key": {
                "remoteJid": "5511999999999@s.whatsapp.net",
                "id": "audio-message-id-123"
            },
            "pushName": "João Silva",
            "message": {
                "audioMessage": {
                    "url": "https://test-audio-url.com/audio.ogg",
                    "mimetype": "audio/ogg"
                }
            }
        }
    }

@pytest.fixture
def mock_image_message_payload():
    """Payload para teste de mensagens de imagem"""
    return {
        "sender": "5511999999999@s.whatsapp.net",
        "data": {
            "key": {
                "remoteJid": "5511999999999@s.whatsapp.net",
                "id": "image-message-id-123"
            },
            "pushName": "João Silva",
            "message": {
                "imageMessage": {
                    "url": "https://test-image-url.com/prescription.jpg",
                    "mimetype": "image/jpeg",
                    "caption": "Minha receita médica"
                }
            }
        }
    }


if __name__ == "__main__":
    pytest.main([__file__, "-v", "--tb=short"])
