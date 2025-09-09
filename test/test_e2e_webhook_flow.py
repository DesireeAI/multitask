# test/test_e2e_webhook_flow.py
"""
Teste End-to-End específico para o fluxo de webhook do WhatsApp

Este teste foca especificamente no processamento de webhooks,
validando todo o pipeline desde o recebimento da mensagem
até a resposta final ao usuário.
"""

import pytest
import json
from unittest.mock import AsyncMock, patch, MagicMock
from fastapi.testclient import TestClient
from datetime import datetime, timedelta

from main import app


class TestE2EWebhookFlow:
    """
    Testes End-to-End para o fluxo completo de webhook
    """
    
    @pytest.fixture
    def client(self):
        """Cliente de teste FastAPI"""
        return TestClient(app)
    
    @pytest.mark.asyncio
    @pytest.mark.e2e
    async def test_webhook_text_message_complete_flow(
        self, 
        client, 
        sample_clinic_config,
        sample_patient_data,
        webhook_payload_template
    ):
        """
        Teste E2E: Processamento completo de mensagem de texto via webhook
        
        Fluxo testado:
        1. Recebimento do webhook
        2. Identificação da clínica
        3. Criação/recuperação de thread
        4. Processamento pelo agente de triagem
        5. Envio da resposta via WhatsApp
        6. Persistência dos dados
        """
        
        # Preparar payload do webhook
        webhook_payload_template["data"]["message"]["conversation"] = "Olá, gostaria de agendar uma consulta"
        
        # Mock da identificação da clínica
        with patch('main.create_async_client') as mock_supabase:
            mock_client = AsyncMock()
            mock_supabase.return_value = mock_client
            
            # Mock para encontrar clínica pelo número
            mock_table = AsyncMock()
            mock_client.table.return_value = mock_table
            mock_table.select.return_value = mock_table
            mock_table.eq.return_value = mock_table
            mock_table.execute.return_value = AsyncMock(data=[{
                "clinic_id": sample_clinic_config["clinic_id"]
            }])
            
            # Mock RPC call
            mock_client.rpc.return_value = AsyncMock(execute=AsyncMock())
            
            # Mock do agente de triagem
            with patch('bot_agents.triage_agent.initialize_triage_agent') as mock_init_agent:
                mock_agent = AsyncMock()
                mock_init_agent.return_value = mock_agent
                
                expected_response = {
                    "text": "Olá! Vou ajudar você a agendar uma consulta. Primeiro, preciso saber qual especialidade você procura. Temos: Cardiologia, Dermatologia, Ortopedia. Qual você prefere?",
                    "metadata": {
                        "intent": "scheduling",
                        "step": "specialty",
                        "phone_number": sample_patient_data["phone"],
                        "clinic_id": sample_clinic_config["clinic_id"],
                        "attempts": 0
                    }
                }
                
                # Mock do processamento do agente
                with patch('main.run_agent_with_retry', return_value=expected_response):
                    
                    # Mock da criação de thread OpenAI
                    with patch('main.get_or_create_thread', return_value="test-thread-123"):
                        
                        # Mock do histórico da thread
                        with patch('main.get_thread_history', return_value="Histórico vazio"):
                            
                            # Mock do envio de resposta
                            with patch('main.send_response', return_value=True) as mock_send_response:
                                
                                # Mock do cliente OpenAI para adicionar mensagens
                                with patch('main.client') as mock_openai:
                                    mock_openai.beta.threads.messages.create = AsyncMock()
                                    
                                    # Executar o webhook
                                    response = client.post("/webhook", json=webhook_payload_template)
                                    
                                    # Validações
                                    assert response.status_code == 200
                                    assert response.json()["status"] == "success"
                                    assert response.json()["message"] == "Processed and responded"
                                    
                                    # Verificar se o agente foi inicializado
                                    mock_init_agent.assert_called_once_with(sample_clinic_config["clinic_id"])
                                    
                                    # Verificar se a resposta foi enviada
                                    mock_send_response.assert_called_once()
                                    
                                    # Verificar argumentos da resposta
                                    call_args = mock_send_response.call_args
                                    assert call_args[0][0] == sample_patient_data["remotejid"]  # phone_number
                                    assert call_args[0][1] == sample_patient_data["remotejid"]  # user_id
                                    assert call_args[0][2] == expected_response  # response_data
                                    assert call_args[1]["clinic_id"] == sample_clinic_config["clinic_id"]
                                    
                                    # Verificar se mensagem foi adicionada à thread
                                    mock_openai.beta.threads.messages.create.assert_called()
    
    @pytest.mark.asyncio
    @pytest.mark.e2e
    async def test_webhook_audio_message_processing(
        self,
        client,
        sample_clinic_config,
        sample_patient_data
    ):
        """
        Teste E2E: Processamento de mensagem de áudio via webhook
        
        Fluxo testado:
        1. Recebimento de mensagem de áudio
        2. Transcrição do áudio
        3. Processamento como mensagem de texto
        4. Resposta em áudio (se solicitado)
        """
        
        # Payload para mensagem de áudio
        audio_payload = {
            "sender": sample_patient_data["remotejid"],
            "data": {
                "key": {
                    "remoteJid": sample_patient_data["remotejid"],
                    "id": "audio-message-id-123"
                },
                "pushName": sample_patient_data["push_name"],
                "message": {
                    "audioMessage": {
                        "url": "https://test-audio-url.com/audio.ogg",
                        "mimetype": "audio/ogg"
                    }
                }
            }
        }
        
        # Mock da identificação da clínica
        with patch('main.create_async_client') as mock_supabase:
            mock_client = AsyncMock()
            mock_supabase.return_value = mock_client
            
            mock_table = AsyncMock()
            mock_client.table.return_value = mock_table
            mock_table.select.return_value = mock_table
            mock_table.eq.return_value = mock_table
            mock_table.execute.return_value = AsyncMock(data=[{
                "clinic_id": sample_clinic_config["clinic_id"]
            }])
            
            mock_client.rpc.return_value = AsyncMock(execute=AsyncMock())
            
            # Mock do processamento de áudio
            with patch('main.fetch_media_base64', return_value={
                "type": "audio",
                "transcription": "Olá, gostaria de agendar uma consulta, responda em áudio por favor"
            }) as mock_fetch_media:
                
                # Mock do agente de triagem
                with patch('bot_agents.triage_agent.initialize_triage_agent') as mock_init_agent:
                    mock_agent = AsyncMock()
                    mock_init_agent.return_value = mock_agent
                    
                    expected_response = {
                        "text": "Olá! Vou ajudar você a agendar uma consulta. Qual especialidade você procura?",
                        "metadata": {
                            "intent": "scheduling",
                            "step": "specialty",
                            "phone_number": sample_patient_data["phone"],
                            "clinic_id": sample_clinic_config["clinic_id"]
                        }
                    }
                    
                    with patch('main.run_agent_with_retry', return_value=expected_response):
                        with patch('main.get_or_create_thread', return_value="test-thread-123"):
                            with patch('main.get_thread_history', return_value=""):
                                with patch('main.send_response', return_value=True) as mock_send_response:
                                    with patch('main.client') as mock_openai:
                                        mock_openai.beta.threads.messages.create = AsyncMock()
                                        
                                        # Executar o webhook
                                        response = client.post("/webhook", json=audio_payload)
                                        
                                        # Validações
                                        assert response.status_code == 200
                                        assert response.json()["status"] == "success"
                                        
                                        # Verificar se áudio foi processado
                                        mock_fetch_media.assert_called_once()
                                        
                                        # Verificar se resposta foi enviada com preferência de áudio
                                        mock_send_response.assert_called_once()
                                        call_args = mock_send_response.call_args
                                        assert call_args[0][3] == True  # prefer_audio = True
    
    @pytest.mark.asyncio
    @pytest.mark.e2e
    async def test_webhook_image_message_processing(
        self,
        client,
        sample_clinic_config,
        sample_patient_data
    ):
        """
        Teste E2E: Processamento de mensagem de imagem via webhook
        
        Fluxo testado:
        1. Recebimento de mensagem de imagem
        2. Análise da imagem (prescrição médica)
        3. Extração de dados médicos
        4. Processamento e resposta
        """
        
        # Payload para mensagem de imagem
        image_payload = {
            "sender": sample_patient_data["remotejid"],
            "data": {
                "key": {
                    "remoteJid": sample_patient_data["remotejid"],
                    "id": "image-message-id-123"
                },
                "pushName": sample_patient_data["push_name"],
                "message": {
                    "imageMessage": {
                        "url": "https://test-image-url.com/prescription.jpg",
                        "mimetype": "image/jpeg",
                        "caption": "Minha receita médica"
                    }
                }
            }
        }
        
        # Mock da identificação da clínica
        with patch('main.create_async_client') as mock_supabase:
            mock_client = AsyncMock()
            mock_supabase.return_value = mock_client
            
            mock_table = AsyncMock()
            mock_client.table.return_value = mock_table
            mock_table.select.return_value = mock_table
            mock_table.eq.return_value = mock_table
            mock_table.execute.return_value = AsyncMock(data=[{
                "clinic_id": sample_clinic_config["clinic_id"]
            }])
            
            mock_client.rpc.return_value = AsyncMock(execute=AsyncMock())
            
            # Mock do processamento de imagem
            with patch('main.fetch_media_base64', return_value={
                "type": "image",
                "base64": "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg==",
                "mimetype": "image/jpeg"
            }) as mock_fetch_media:
                
                # Mock do redimensionamento de imagem
                with patch('main.resize_image_to_thumbnail', return_value="base64-resized-image"):
                    
                    # Mock da análise de imagem
                    medical_analysis = {
                        "is_medical_document": True,
                        "patient_name": "João Silva Santos",
                        "doctor_name": "Dr. Carlos Cardio",
                        "medications": ["Losartana 50mg", "Sinvastatina 20mg"],
                        "document_date": "2025-01-10"
                    }
                    
                    with patch('main.analyze_image', return_value=json.dumps(medical_analysis)):
                        
                        # Mock do agente de triagem
                        with patch('bot_agents.triage_agent.initialize_triage_agent') as mock_init_agent:
                            mock_agent = AsyncMock()
                            mock_init_agent.return_value = mock_agent
                            
                            expected_response = {
                                "text": "Recebi sua prescrição médica. Vou ajudar você a agendar uma consulta com base nessas informações.",
                                "metadata": {
                                    "intent": "scheduling",
                                    "step": "prescription_received",
                                    "phone_number": sample_patient_data["phone"],
                                    "clinic_id": sample_clinic_config["clinic_id"]
                                }
                            }
                            
                            with patch('main.run_agent_with_retry', return_value=expected_response):
                                with patch('main.get_or_create_thread', return_value="test-thread-123"):
                                    with patch('main.get_thread_history', return_value=""):
                                        with patch('main.send_response', return_value=True) as mock_send_response:
                                            with patch('main.client') as mock_openai:
                                                mock_openai.beta.threads.messages.create = AsyncMock()
                                                
                                                # Mock do upsert_lead para salvar dados da prescrição
                                                with patch('main.upsert_lead') as mock_upsert:
                                                    
                                                    # Executar o webhook
                                                    response = client.post("/webhook", json=image_payload)
                                                    
                                                    # Validações
                                                    assert response.status_code == 200
                                                    assert response.json()["status"] == "success"
                                                    
                                                    # Verificar se imagem foi processada
                                                    mock_fetch_media.assert_called_once()
                                                    
                                                    # Verificar se dados médicos foram salvos
                                                    mock_upsert.assert_called()
                                                    
                                                    # Verificar se resposta foi enviada
                                                    mock_send_response.assert_called_once()
    
    @pytest.mark.asyncio
    @pytest.mark.e2e
    async def test_webhook_error_handling_invalid_sender(self, client):
        """
        Teste E2E: Tratamento de erro para remetente inválido
        """
        
        invalid_payload = {
            "sender": "invalid-sender",
            "data": {
                "key": {
                    "remoteJid": "invalid@domain.com",
                    "id": "test-message-id"
                },
                "message": {
                    "conversation": "Teste"
                }
            }
        }
        
        response = client.post("/webhook", json=invalid_payload)
        
        assert response.status_code == 200
        assert response.json()["status"] == "error"
        assert "Invalid sender number" in response.json()["message"]
    
    @pytest.mark.asyncio
    @pytest.mark.e2e
    async def test_webhook_error_handling_clinic_not_found(
        self,
        client,
        sample_patient_data
    ):
        """
        Teste E2E: Tratamento de erro quando clínica não é encontrada
        """
        
        payload = {
            "sender": sample_patient_data["remotejid"],
            "data": {
                "key": {
                    "remoteJid": sample_patient_data["remotejid"],
                    "id": "test-message-id"
                },
                "pushName": sample_patient_data["push_name"],
                "message": {
                    "conversation": "Teste"
                }
            }
        }
        
        # Mock Supabase para retornar clínica não encontrada
        with patch('main.create_async_client') as mock_supabase:
            mock_client = AsyncMock()
            mock_supabase.return_value = mock_client
            
            mock_table = AsyncMock()
            mock_client.table.return_value = mock_table
            mock_table.select.return_value = mock_table
            mock_table.eq.return_value = mock_table
            mock_table.execute.return_value = AsyncMock(data=[])  # Nenhuma clínica encontrada
            
            response = client.post("/webhook", json=payload)
            
            assert response.status_code == 200
            assert response.json()["status"] == "error"
            assert "Clinic not found" in response.json()["message"]
    
    @pytest.mark.asyncio
    @pytest.mark.e2e
    async def test_webhook_message_buffering_system(
        self,
        client,
        sample_clinic_config,
        sample_patient_data,
        webhook_payload_template
    ):
        """
        Teste E2E: Sistema de buffer de mensagens
        
        Testa o comportamento quando o usuário envia múltiplas mensagens
        em sequência rápida, validando que elas são agrupadas.
        """
        
        # Mock da identificação da clínica
        with patch('main.create_async_client') as mock_supabase:
            mock_client = AsyncMock()
            mock_supabase.return_value = mock_client
            
            mock_table = AsyncMock()
            mock_client.table.return_value = mock_table
            mock_table.select.return_value = mock_table
            mock_table.eq.return_value = mock_table
            mock_table.execute.return_value = AsyncMock(data=[{
                "clinic_id": sample_clinic_config["clinic_id"]
            }])
            
            mock_client.rpc.return_value = AsyncMock(execute=AsyncMock())
            
            # Primeira mensagem (deve ser bufferizada)
            webhook_payload_template["data"]["message"]["conversation"] = "Olá"
            webhook_payload_template["data"]["key"]["id"] = "msg-1"
            
            # Mock do buffer para simular espera
            with patch('main.collect_messages', return_value="") as mock_collect:
                response1 = client.post("/webhook", json=webhook_payload_template)
                
                assert response1.status_code == 200
                assert response1.json()["status"] == "success"
                assert response1.json()["message"] == "Waiting for more messages"
            
            # Segunda mensagem (deve processar o buffer completo)
            webhook_payload_template["data"]["message"]["conversation"] = "Gostaria de agendar"
            webhook_payload_template["data"]["key"]["id"] = "msg-2"
            
            combined_message = "Olá Gostaria de agendar"
            
            with patch('main.collect_messages', return_value=combined_message):
                with patch('bot_agents.triage_agent.initialize_triage_agent') as mock_init_agent:
                    mock_agent = AsyncMock()
                    mock_init_agent.return_value = mock_agent
                    
                    expected_response = {
                        "text": "Olá! Vou ajudar você a agendar uma consulta.",
                        "metadata": {
                            "intent": "scheduling",
                            "step": "specialty",
                            "phone_number": sample_patient_data["phone"],
                            "clinic_id": sample_clinic_config["clinic_id"]
                        }
                    }
                    
                    with patch('main.run_agent_with_retry', return_value=expected_response):
                        with patch('main.get_or_create_thread', return_value="test-thread-123"):
                            with patch('main.get_thread_history', return_value=""):
                                with patch('main.send_response', return_value=True) as mock_send_response:
                                    with patch('main.client') as mock_openai:
                                        mock_openai.beta.threads.messages.create = AsyncMock()
                                        
                                        response2 = client.post("/webhook", json=webhook_payload_template)
                                        
                                        assert response2.status_code == 200
                                        assert response2.json()["status"] == "success"
                                        
                                        # Verificar se mensagem combinada foi processada
                                        mock_send_response.assert_called_once()
    
    @pytest.mark.asyncio
    @pytest.mark.e2e
    async def test_webhook_thread_management(
        self,
        client,
        sample_clinic_config,
        sample_patient_data,
        webhook_payload_template
    ):
        """
        Teste E2E: Gerenciamento de threads do OpenAI
        
        Testa criação, reutilização e persistência de threads.
        """
        
        webhook_payload_template["data"]["message"]["conversation"] = "Primeira mensagem"
        
        # Mock da identificação da clínica
        with patch('main.create_async_client') as mock_supabase:
            mock_client = AsyncMock()
            mock_supabase.return_value = mock_client
            
            mock_table = AsyncMock()
            mock_client.table.return_value = mock_table
            mock_table.select.return_value = mock_table
            mock_table.eq.return_value = mock_table
            mock_table.execute.return_value = AsyncMock(data=[{
                "clinic_id": sample_clinic_config["clinic_id"]
            }])
            
            mock_client.rpc.return_value = AsyncMock(execute=AsyncMock())
            
            # Mock do get_lead para simular usuário novo (sem thread)
            with patch('main.get_lead', return_value=None):
                
                # Mock do cliente OpenAI
                with patch('main.client') as mock_openai:
                    mock_thread = AsyncMock()
                    mock_thread.id = "new-thread-123"
                    mock_openai.beta.threads.create.return_value = mock_thread
                    mock_openai.beta.threads.messages.create = AsyncMock()
                    mock_openai.beta.threads.messages.list.return_value = AsyncMock(data=[])
                    
                    # Mock do upsert_lead
                    with patch('main.upsert_lead') as mock_upsert:
                        
                        # Mock do agente
                        with patch('bot_agents.triage_agent.initialize_triage_agent') as mock_init_agent:
                            mock_agent = AsyncMock()
                            mock_init_agent.return_value = mock_agent
                            
                            expected_response = {
                                "text": "Olá! Como posso ajudar?",
                                "metadata": {
                                    "intent": "greeting",
                                    "step": "initial",
                                    "phone_number": sample_patient_data["phone"],
                                    "clinic_id": sample_clinic_config["clinic_id"]
                                }
                            }
                            
                            with patch('main.run_agent_with_retry', return_value=expected_response):
                                with patch('main.send_response', return_value=True):
                                    
                                    # Primeira requisição - deve criar nova thread
                                    response = client.post("/webhook", json=webhook_payload_template)
                                    
                                    assert response.status_code == 200
                                    assert response.json()["status"] == "success"
                                    
                                    # Verificar se thread foi criada
                                    mock_openai.beta.threads.create.assert_called_once()
                                    
                                    # Verificar se lead foi salvo com thread_id
                                    mock_upsert.assert_called()
                                    call_args = mock_upsert.call_args[0][1]  # LeadData object
                                    assert call_args.thread_id == "new-thread-123"
            
            # Simular segunda mensagem do mesmo usuário - deve reutilizar thread
            webhook_payload_template["data"]["message"]["conversation"] = "Segunda mensagem"
            
            # Mock do get_lead para retornar thread existente
            with patch('main.get_lead', return_value={
                "thread_id": "existing-thread-456",
                "nome_cliente": sample_patient_data["nome_completo"]
            }):
                
                with patch('main.client') as mock_openai:
                    mock_openai.beta.threads.create.return_value = None  # Não deve ser chamado
                    mock_openai.beta.threads.messages.create = AsyncMock()
                    mock_openai.beta.threads.messages.list.return_value = AsyncMock(data=[])
                    
                    with patch('bot_agents.triage_agent.initialize_triage_agent') as mock_init_agent:
                        mock_agent = AsyncMock()
                        mock_init_agent.return_value = mock_agent
                        
                        expected_response = {
                            "text": f"Olá novamente, {sample_patient_data['nome_completo']}!",
                            "metadata": {
                                "intent": "greeting",
                                "step": "returning_user",
                                "phone_number": sample_patient_data["phone"],
                                "clinic_id": sample_clinic_config["clinic_id"]
                            }
                        }
                        
                        with patch('main.run_agent_with_retry', return_value=expected_response):
                            with patch('main.send_response', return_value=True):
                                
                                response = client.post("/webhook", json=webhook_payload_template)
                                
                                assert response.status_code == 200
                                assert response.json()["status"] == "success"
                                
                                # Verificar que nova thread NÃO foi criada
                                mock_openai.beta.threads.create.assert_not_called()


if __name__ == "__main__":
    pytest.main([__file__, "-v", "--tb=short"])
