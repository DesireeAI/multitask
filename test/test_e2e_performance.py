# test/test_e2e_performance.py
"""
Testes End-to-End de Performance e Carga

Este módulo contém testes para validar a performance do sistema
sob diferentes condições de carga e stress.
"""

import pytest
import asyncio
import time
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import AsyncMock, patch
from fastapi.testclient import TestClient

from main import app


class TestE2EPerformance:
    """
    Testes de performance e carga do sistema
    """
    
    @pytest.fixture
    def client(self):
        """Cliente de teste FastAPI"""
        return TestClient(app)
    
    @pytest.mark.slow
    @pytest.mark.e2e
    def test_concurrent_webhook_processing(
        self,
        client,
        sample_clinic_config,
        sample_patient_data
    ):
        """
        Teste de performance: Processamento concorrente de webhooks
        
        Simula múltiplos usuários enviando mensagens simultaneamente
        para testar a capacidade do sistema de processar requisições
        concorrentes sem degradação significativa de performance.
        """
        
        # Configurar múltiplos usuários
        num_users = 10
        messages_per_user = 3
        
        users = [
            {
                "remotejid": f"551199999999{i:02d}@s.whatsapp.net",
                "phone": f"1199999999{i:02d}",
                "push_name": f"Usuário {i}"
            }
            for i in range(num_users)
        ]
        
        # Criar payloads para cada usuário
        def create_payload(user, message_index):
            return {
                "sender": user["remotejid"],
                "data": {
                    "key": {
                        "remoteJid": user["remotejid"],
                        "id": f"msg-{user['phone']}-{message_index}"
                    },
                    "pushName": user["push_name"],
                    "message": {
                        "conversation": f"Mensagem {message_index} do {user['push_name']}"
                    }
                }
            }
        
        # Mock das dependências externas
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
            
            with patch('bot_agents.triage_agent.initialize_triage_agent') as mock_init_agent:
                mock_agent = AsyncMock()
                mock_init_agent.return_value = mock_agent
                
                def mock_agent_response(input_data):
                    return {
                        "text": f"Resposta para: {input_data}",
                        "metadata": {
                            "intent": "greeting",
                            "step": "initial",
                            "phone_number": "11999999999",
                            "clinic_id": sample_clinic_config["clinic_id"]
                        }
                    }
                
                with patch('main.run_agent_with_retry', side_effect=mock_agent_response):
                    with patch('main.get_or_create_thread', return_value="test-thread"):
                        with patch('main.get_thread_history', return_value=""):
                            with patch('main.send_response', return_value=True):
                                with patch('main.client') as mock_openai:
                                    mock_openai.beta.threads.messages.create = AsyncMock()
                                    
                                    # Função para enviar uma requisição
                                    def send_request(payload):
                                        start_time = time.time()
                                        response = client.post("/webhook", json=payload)
                                        end_time = time.time()
                                        
                                        return {
                                            "status_code": response.status_code,
                                            "response_time": end_time - start_time,
                                            "success": response.json().get("status") == "success"
                                        }
                                    
                                    # Gerar todas as requisições
                                    all_payloads = [
                                        create_payload(user, msg_idx)
                                        for user in users
                                        for msg_idx in range(messages_per_user)
                                    ]
                                    
                                    # Executar requisições concorrentemente
                                    start_time = time.time()
                                    
                                    with ThreadPoolExecutor(max_workers=20) as executor:
                                        results = list(executor.map(send_request, all_payloads))
                                    
                                    end_time = time.time()
                                    total_time = end_time - start_time
                                    
                                    # Analisar resultados
                                    successful_requests = sum(1 for r in results if r["success"])
                                    total_requests = len(results)
                                    response_times = [r["response_time"] for r in results]
                                    
                                    avg_response_time = sum(response_times) / len(response_times)
                                    max_response_time = max(response_times)
                                    min_response_time = min(response_times)
                                    
                                    # Validações de performance
                                    assert successful_requests == total_requests, f"Apenas {successful_requests}/{total_requests} requisições foram bem-sucedidas"
                                    assert avg_response_time < 2.0, f"Tempo médio de resposta muito alto: {avg_response_time:.2f}s"
                                    assert max_response_time < 5.0, f"Tempo máximo de resposta muito alto: {max_response_time:.2f}s"
                                    assert total_time < 30.0, f"Tempo total muito alto: {total_time:.2f}s"
                                    
                                    # Log dos resultados
                                    print(f"\n=== Resultados do Teste de Performance ===")
                                    print(f"Total de requisições: {total_requests}")
                                    print(f"Requisições bem-sucedidas: {successful_requests}")
                                    print(f"Taxa de sucesso: {(successful_requests/total_requests)*100:.1f}%")
                                    print(f"Tempo total: {total_time:.2f}s")
                                    print(f"Tempo médio por requisição: {avg_response_time:.3f}s")
                                    print(f"Tempo mínimo: {min_response_time:.3f}s")
                                    print(f"Tempo máximo: {max_response_time:.3f}s")
                                    print(f"Throughput: {total_requests/total_time:.1f} req/s")
    
    @pytest.mark.slow
    @pytest.mark.e2e
    def test_memory_usage_under_load(
        self,
        client,
        sample_clinic_config
    ):
        """
        Teste de performance: Uso de memória sob carga
        
        Monitora o uso de memória durante processamento intensivo
        para detectar vazamentos de memória.
        """
        
        import psutil
        import gc
        
        # Obter processo atual
        process = psutil.Process()
        initial_memory = process.memory_info().rss / 1024 / 1024  # MB
        
        # Configurar teste de carga
        num_requests = 50
        
        payload_template = {
            "sender": "5511999999999@s.whatsapp.net",
            "data": {
                "key": {
                    "remoteJid": "5511999999999@s.whatsapp.net",
                    "id": "memory-test-msg"
                },
                "pushName": "Teste Memória",
                "message": {
                    "conversation": "Teste de uso de memória"
                }
            }
        }
        
        memory_measurements = []
        
        # Mock das dependências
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
            
            with patch('bot_agents.triage_agent.initialize_triage_agent') as mock_init_agent:
                mock_agent = AsyncMock()
                mock_init_agent.return_value = mock_agent
                
                expected_response = {
                    "text": "Resposta de teste de memória",
                    "metadata": {
                        "intent": "greeting",
                        "step": "initial",
                        "phone_number": "11999999999",
                        "clinic_id": sample_clinic_config["clinic_id"]
                    }
                }
                
                with patch('main.run_agent_with_retry', return_value=expected_response):
                    with patch('main.get_or_create_thread', return_value="test-thread"):
                        with patch('main.get_thread_history', return_value=""):
                            with patch('main.send_response', return_value=True):
                                with patch('main.client') as mock_openai:
                                    mock_openai.beta.threads.messages.create = AsyncMock()
                                    
                                    # Executar requisições e monitorar memória
                                    for i in range(num_requests):
                                        payload = payload_template.copy()
                                        payload["data"]["key"]["id"] = f"memory-test-msg-{i}"
                                        
                                        response = client.post("/webhook", json=payload)
                                        assert response.status_code == 200
                                        
                                        # Medir memória a cada 10 requisições
                                        if i % 10 == 0:
                                            gc.collect()  # Forçar coleta de lixo
                                            current_memory = process.memory_info().rss / 1024 / 1024  # MB
                                            memory_measurements.append(current_memory)
                                    
                                    # Coleta final
                                    gc.collect()
                                    final_memory = process.memory_info().rss / 1024 / 1024  # MB
                                    
                                    # Analisar uso de memória
                                    memory_growth = final_memory - initial_memory
                                    max_memory = max(memory_measurements) if memory_measurements else final_memory
                                    
                                    # Validações
                                    assert memory_growth < 100, f"Crescimento de memória muito alto: {memory_growth:.1f}MB"
                                    assert max_memory < initial_memory + 200, f"Pico de memória muito alto: {max_memory:.1f}MB"
                                    
                                    # Log dos resultados
                                    print(f"\n=== Resultados do Teste de Memória ===")
                                    print(f"Memória inicial: {initial_memory:.1f}MB")
                                    print(f"Memória final: {final_memory:.1f}MB")
                                    print(f"Crescimento: {memory_growth:.1f}MB")
                                    print(f"Pico máximo: {max_memory:.1f}MB")
                                    print(f"Requisições processadas: {num_requests}")
    
    @pytest.mark.slow
    @pytest.mark.e2e
    def test_database_connection_pool_under_load(
        self,
        client,
        sample_clinic_config
    ):
        """
        Teste de performance: Pool de conexões do banco sob carga
        
        Testa o comportamento do pool de conexões do Supabase
        sob alta demanda de requisições simultâneas.
        """
        
        num_concurrent_requests = 20
        
        payload_template = {
            "sender": "5511999999999@s.whatsapp.net",
            "data": {
                "key": {
                    "remoteJid": "5511999999999@s.whatsapp.net",
                    "id": "db-pool-test-msg"
                },
                "pushName": "Teste DB Pool",
                "message": {
                    "conversation": "Teste de pool de conexões"
                }
            }
        }
        
        # Contador para simular delay no banco
        call_count = 0
        
        async def mock_db_operation(*args, **kwargs):
            nonlocal call_count
            call_count += 1
            # Simular delay variável do banco
            await asyncio.sleep(0.1 + (call_count % 3) * 0.05)
            return AsyncMock(data=[{"clinic_id": sample_clinic_config["clinic_id"]}])
        
        # Mock com delay simulado
        with patch('main.create_async_client') as mock_supabase:
            mock_client = AsyncMock()
            mock_supabase.return_value = mock_client
            
            mock_table = AsyncMock()
            mock_client.table.return_value = mock_table
            mock_table.select.return_value = mock_table
            mock_table.eq.return_value = mock_table
            mock_table.execute = mock_db_operation
            
            mock_client.rpc.return_value = AsyncMock(execute=AsyncMock())
            
            with patch('bot_agents.triage_agent.initialize_triage_agent') as mock_init_agent:
                mock_agent = AsyncMock()
                mock_init_agent.return_value = mock_agent
                
                expected_response = {
                    "text": "Resposta de teste de pool DB",
                    "metadata": {
                        "intent": "greeting",
                        "step": "initial",
                        "phone_number": "11999999999",
                        "clinic_id": sample_clinic_config["clinic_id"]
                    }
                }
                
                with patch('main.run_agent_with_retry', return_value=expected_response):
                    with patch('main.get_or_create_thread', return_value="test-thread"):
                        with patch('main.get_thread_history', return_value=""):
                            with patch('main.send_response', return_value=True):
                                with patch('main.client') as mock_openai:
                                    mock_openai.beta.threads.messages.create = AsyncMock()
                                    
                                    # Função para enviar requisição
                                    def send_request(request_id):
                                        payload = payload_template.copy()
                                        payload["data"]["key"]["id"] = f"db-pool-test-msg-{request_id}"
                                        
                                        start_time = time.time()
                                        response = client.post("/webhook", json=payload)
                                        end_time = time.time()
                                        
                                        return {
                                            "request_id": request_id,
                                            "status_code": response.status_code,
                                            "response_time": end_time - start_time,
                                            "success": response.json().get("status") == "success"
                                        }
                                    
                                    # Executar requisições concorrentemente
                                    start_time = time.time()
                                    
                                    with ThreadPoolExecutor(max_workers=num_concurrent_requests) as executor:
                                        results = list(executor.map(
                                            send_request,
                                            range(num_concurrent_requests)
                                        ))
                                    
                                    end_time = time.time()
                                    total_time = end_time - start_time
                                    
                                    # Analisar resultados
                                    successful_requests = sum(1 for r in results if r["success"])
                                    response_times = [r["response_time"] for r in results]
                                    
                                    avg_response_time = sum(response_times) / len(response_times)
                                    
                                    # Validações
                                    assert successful_requests == num_concurrent_requests, f"Falha em requisições: {successful_requests}/{num_concurrent_requests}"
                                    assert avg_response_time < 3.0, f"Tempo médio muito alto com pool DB: {avg_response_time:.2f}s"
                                    assert total_time < 10.0, f"Tempo total muito alto: {total_time:.2f}s"
                                    
                                    # Log dos resultados
                                    print(f"\n=== Resultados do Teste de Pool DB ===")
                                    print(f"Requisições simultâneas: {num_concurrent_requests}")
                                    print(f"Requisições bem-sucedidas: {successful_requests}")
                                    print(f"Tempo total: {total_time:.2f}s")
                                    print(f"Tempo médio por requisição: {avg_response_time:.3f}s")
                                    print(f"Throughput: {num_concurrent_requests/total_time:.1f} req/s")
    
    @pytest.mark.slow
    @pytest.mark.e2e
    def test_agent_processing_performance(
        self,
        client,
        sample_clinic_config
    ):
        """
        Teste de performance: Processamento de agentes
        
        Mede o tempo de processamento dos agentes com diferentes
        tipos de mensagens e complexidades.
        """
        
        test_messages = [
            {
                "type": "simple_greeting",
                "message": "Olá",
                "expected_processing_time": 0.5
            },
            {
                "type": "scheduling_request",
                "message": "Gostaria de agendar uma consulta de cardiologia para a próxima semana",
                "expected_processing_time": 1.0
            },
            {
                "type": "complex_query",
                "message": "Preciso agendar uma consulta de retorno com o Dr. Carlos, tenho convênio Unimed, e gostaria de saber os horários disponíveis para a próxima segunda-feira de manhã, preferencialmente às 9h",
                "expected_processing_time": 1.5
            },
            {
                "type": "payment_request",
                "message": "Quero pagar minha consulta agendada, meu CPF é 123.456.789-01",
                "expected_processing_time": 1.2
            }
        ]
        
        performance_results = []
        
        # Mock das dependências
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
            
            with patch('bot_agents.triage_agent.initialize_triage_agent') as mock_init_agent:
                mock_agent = AsyncMock()
                mock_init_agent.return_value = mock_agent
                
                def mock_agent_response(input_data):
                    # Simular delay baseado na complexidade da mensagem
                    import json
                    try:
                        data = json.loads(input_data)
                        message = data.get("message", "")
                    except:
                        message = str(input_data)
                    
                    # Delay simulado baseado no tamanho da mensagem
                    delay = len(message) * 0.001  # 1ms por caractere
                    time.sleep(delay)
                    
                    return {
                        "text": f"Resposta processada para: {message[:50]}...",
                        "metadata": {
                            "intent": "processed",
                            "step": "completed",
                            "phone_number": "11999999999",
                            "clinic_id": sample_clinic_config["clinic_id"]
                        }
                    }
                
                with patch('main.run_agent_with_retry', side_effect=mock_agent_response):
                    with patch('main.get_or_create_thread', return_value="test-thread"):
                        with patch('main.get_thread_history', return_value=""):
                            with patch('main.send_response', return_value=True):
                                with patch('main.client') as mock_openai:
                                    mock_openai.beta.threads.messages.create = AsyncMock()
                                    
                                    # Testar cada tipo de mensagem
                                    for test_case in test_messages:
                                        payload = {
                                            "sender": "5511999999999@s.whatsapp.net",
                                            "data": {
                                                "key": {
                                                    "remoteJid": "5511999999999@s.whatsapp.net",
                                                    "id": f"perf-test-{test_case['type']}"
                                                },
                                                "pushName": "Teste Performance",
                                                "message": {
                                                    "conversation": test_case["message"]
                                                }
                                            }
                                        }
                                        
                                        # Executar múltiplas vezes para obter média
                                        times = []
                                        for _ in range(5):
                                            start_time = time.time()
                                            response = client.post("/webhook", json=payload)
                                            end_time = time.time()
                                            
                                            assert response.status_code == 200
                                            times.append(end_time - start_time)
                                        
                                        avg_time = sum(times) / len(times)
                                        
                                        performance_results.append({
                                            "type": test_case["type"],
                                            "avg_time": avg_time,
                                            "expected_time": test_case["expected_processing_time"],
                                            "message_length": len(test_case["message"])
                                        })
                                        
                                        # Validação individual
                                        assert avg_time < test_case["expected_processing_time"] * 2, \
                                            f"Processamento de {test_case['type']} muito lento: {avg_time:.3f}s"
        
        # Análise geral dos resultados
        total_avg_time = sum(r["avg_time"] for r in performance_results) / len(performance_results)
        
        print(f"\n=== Resultados do Teste de Performance de Agentes ===")
        for result in performance_results:
            print(f"{result['type']}: {result['avg_time']:.3f}s (esperado: <{result['expected_time']}s)")
        print(f"Tempo médio geral: {total_avg_time:.3f}s")
        
        # Validação geral
        assert total_avg_time < 1.0, f"Tempo médio geral muito alto: {total_avg_time:.3f}s"


if __name__ == "__main__":
    pytest.main([__file__, "-v", "--tb=short", "-m", "not slow"])
