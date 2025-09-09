# Guia de Testes End-to-End - Sistema Multitask

## Visão Geral

Este diretório contém uma suíte abrangente de testes end-to-end (E2E) para o sistema Multitask, implementada seguindo as melhores práticas profissionais de desenvolvimento. Os testes cobrem todos os aspectos críticos do sistema, desde o processamento de webhooks até integrações com APIs externas.

## Estrutura dos Testes

### 📁 Arquivos de Teste

- **`conftest.py`** - Configurações globais, fixtures e mocks compartilhados
- **`test_e2e_complete_flow.py`** - Teste principal do fluxo completo do sistema
- **`test_e2e_webhook_flow.py`** - Testes específicos do processamento de webhooks
- **`test_e2e_performance.py`** - Testes de performance e carga
- **`test_appointment_agent.py`** - Testes específicos do agente de lembretes (existente)

### 🎯 Cobertura de Testes

#### 1. Fluxo Completo de Agendamento
- ✅ Saudação inicial e triagem
- ✅ Seleção de especialidade médica
- ✅ Escolha de médico e horário
- ✅ Coleta de dados do paciente
- ✅ Confirmação do agendamento
- ✅ Integração com sistema Klingo
- ✅ Persistência de dados no Supabase

#### 2. Sistema de Pagamentos
- ✅ Coleta de CPF do paciente
- ✅ Validação/criação de cliente no Asaas
- ✅ Geração de link de pagamento
- ✅ Processamento de confirmações
- ✅ Atualização de status no banco

#### 3. Processamento de Webhooks
- ✅ Mensagens de texto
- ✅ Mensagens de áudio com transcrição
- ✅ Mensagens de imagem (prescrições médicas)
- ✅ Sistema de buffer de mensagens
- ✅ Gerenciamento de threads OpenAI
- ✅ Tratamento de erros e recuperação

#### 4. Sistema de Lembretes
- ✅ Identificação de consultas elegíveis
- ✅ Envio automatizado via WhatsApp
- ✅ Agendamento baseado em fuso horário
- ✅ Tratamento de falhas de envio

#### 5. Performance e Carga
- ✅ Processamento concorrente de webhooks
- ✅ Monitoramento de uso de memória
- ✅ Teste de pool de conexões do banco
- ✅ Performance de processamento de agentes

#### 6. Tratamento de Erros
- ✅ Remetentes inválidos
- ✅ Clínicas não encontradas
- ✅ Falhas em APIs externas
- ✅ Limites de tentativas
- ✅ Recuperação graceful

## Como Executar os Testes

### 🔧 Pré-requisitos

**IMPORTANTE**: Sempre use o ambiente virtual `.venv` para executar os testes.

```bash
# 1. Ativar o ambiente virtual (obrigatório)
source .venv/bin/activate

# 2. Instalar dependências de teste
pip install pytest pytest-asyncio pytest-mock psutil

# 3. Verificar instalação
python --version
pytest --version
```

### 🚀 Execução Básica

**Opção 1: Usar o script automatizado (RECOMENDADO)**

```bash
# Script que sempre usa .venv automaticamente
./run_tests.sh simple          # Testes de validação básica
./run_tests.sh fast            # Testes rápidos
./run_tests.sh all             # Todos os testes
./run_tests.sh help            # Ver todas as opções
```

**Opção 2: Execução manual (sempre com .venv)**

```bash
# SEMPRE ativar .venv primeiro
source .venv/bin/activate

# Executar todos os testes E2E
python -m pytest test/ -v -m e2e

# Executar teste específico
python -m pytest test/test_e2e_complete_flow.py -v

# Executar com relatório de cobertura
python -m pytest test/ --cov=. --cov-report=html -m e2e
```

### 🎛️ Opções de Execução

**Com script automatizado:**

```bash
./run_tests.sh simple          # Validação básica
./run_tests.sh webhook         # Testes de webhook
./run_tests.sh complete        # Fluxo completo
./run_tests.sh performance     # Testes de performance
./run_tests.sh fast           # Testes rápidos (sem performance)
./run_tests.sh slow           # Apenas performance
./run_tests.sh coverage       # Com relatório de cobertura
./run_tests.sh all            # TODOS os testes
```

**Execução manual (sempre com .venv ativado):**

```bash
source .venv/bin/activate

# Apenas testes rápidos (excluir testes de performance)
python -m pytest test/ -v -m "e2e and not slow"

# Apenas testes de performance
python -m pytest test/ -v -m "slow"

# Executar em paralelo (se instalado pytest-xdist)
python -m pytest test/ -v -n auto -m e2e

# Parar no primeiro erro
python -m pytest test/ -v -x -m e2e

# Executar com output detalhado
python -m pytest test/ -v -s -m e2e
```

### 📊 Relatórios e Métricas

**Com script automatizado:**

```bash
# Relatório de cobertura completo
./run_tests.sh coverage

# Testes de performance com métricas
./run_tests.sh performance
```

**Manual (sempre com .venv ativado):**

```bash
source .venv/bin/activate

# Gerar relatório HTML de cobertura
python -m pytest test/ --cov=. --cov-report=html --cov-report=term -m e2e
# Relatório será gerado em htmlcov/index.html

# Executar com profiling de performance
python -m pytest test/ -v --profile -m e2e

# Gerar relatório JUnit (para CI/CD)
python -m pytest test/ --junitxml=test-results.xml -m e2e
```

## Configuração de Ambiente

### 🔐 Variáveis de Ambiente

Os testes utilizam variáveis de ambiente mockadas automaticamente. Para testes com APIs reais, configure:

```bash
# .env.test (opcional)
SUPABASE_URL=https://your-test-supabase.supabase.co
SUPABASE_KEY=your-test-supabase-key
OPENAI_API_KEY=your-test-openai-key
KLINGO_API_KEY=your-test-klingo-key
ASAAS_API_KEY=your-test-asaas-key
```

### 🐳 Docker (Opcional)

```bash
# Executar testes em container
docker build -t multitask-tests .
docker run --rm -v $(pwd):/app multitask-tests pytest test/ -v -m e2e
```

## Estrutura de Fixtures e Mocks

### 🎭 Fixtures Principais

- **`sample_clinic_config`** - Configuração de clínica para testes
- **`sample_patient_data`** - Dados de paciente padronizados
- **`sample_appointment_data`** - Dados de agendamento
- **`webhook_payload_template`** - Template de webhook WhatsApp
- **`mock_supabase_client`** - Cliente Supabase mockado
- **`mock_openai_client`** - Cliente OpenAI mockado

### 🎪 Sistema de Mocks

Todos os testes utilizam mocks automáticos para:
- ✅ APIs externas (Klingo, Asaas, WhatsApp)
- ✅ Banco de dados Supabase
- ✅ Cliente OpenAI
- ✅ Operações de arquivo/rede
- ✅ Funções de tempo e data

## Padrões de Teste Implementados

### 🏗️ Arquitetura de Testes

1. **Isolamento Completo** - Cada teste é independente
2. **Mocks Determinísticos** - Respostas previsíveis
3. **Cleanup Automático** - Limpeza de recursos
4. **Fixtures Reutilizáveis** - Configurações compartilhadas
5. **Validação Abrangente** - Estados intermediários e finais

### 📋 Convenções de Nomenclatura

```python
# Padrão de nomes de teste
def test_[component]_[scenario]_[expected_outcome]:
    """
    Teste [Tipo]: [Descrição do cenário]
    
    Fluxo testado:
    1. Ação inicial
    2. Processamento
    3. Validação do resultado
    """
```

### 🔍 Validações Implementadas

- **Códigos de Status HTTP** - Respostas corretas da API
- **Estrutura de Dados** - Formato JSON válido
- **Estados de Negócio** - Transições corretas
- **Persistência** - Dados salvos corretamente
- **Performance** - Tempos de resposta aceitáveis
- **Concorrência** - Comportamento sob carga

## Integração com CI/CD

### 🔄 GitHub Actions (Exemplo)

```yaml
name: E2E Tests

on: [push, pull_request]

jobs:
  e2e-tests:
    runs-on: ubuntu-latest
    
    steps:
    - uses: actions/checkout@v2
    
    - name: Set up Python
      uses: actions/setup-python@v2
      with:
        python-version: '3.9'
    
    - name: Install dependencies
      run: |
        pip install -r requirements.txt
        pip install pytest pytest-asyncio pytest-mock psutil
    
    - name: Run E2E tests
      run: |
        pytest test/ -v -m e2e --junitxml=test-results.xml
    
    - name: Upload test results
      uses: actions/upload-artifact@v2
      with:
        name: test-results
        path: test-results.xml
```

### 📈 Métricas de Qualidade

Os testes geram métricas para:
- **Cobertura de Código** - Percentual de código testado
- **Tempo de Execução** - Performance dos testes
- **Taxa de Sucesso** - Estabilidade dos testes
- **Detecção de Regressões** - Quebras introduzidas

## Troubleshooting

### ❗ Problemas Comuns

#### Testes Falhando com Timeout
```bash
# Aumentar timeout para testes lentos
pytest test/ -v --timeout=60 -m e2e
```

#### Problemas de Memória
```bash
# Executar testes sequencialmente
pytest test/ -v --maxfail=1 -m e2e
```

#### Mocks Não Funcionando
```bash
# Verificar se fixtures estão sendo aplicadas
pytest test/ -v -s --setup-show -m e2e
```

### 🐛 Debug de Testes

```python
# Adicionar breakpoints em testes
import pdb; pdb.set_trace()

# Logs detalhados
import logging
logging.basicConfig(level=logging.DEBUG)
```

### 📞 Suporte

Para dúvidas ou problemas:
1. Verificar logs de execução dos testes
2. Consultar documentação das fixtures
3. Revisar exemplos nos arquivos de teste
4. Criar issue com detalhes do problema

## Próximos Passos

### 🚀 Melhorias Planejadas

- [ ] Testes de integração com banco real
- [ ] Testes de regressão visual
- [ ] Testes de acessibilidade
- [ ] Testes de segurança
- [ ] Benchmarks de performance
- [ ] Testes de disaster recovery

### 🎯 Metas de Qualidade

- **Cobertura**: > 90%
- **Performance**: < 2s por teste
- **Estabilidade**: > 99% de sucesso
- **Manutenibilidade**: Documentação completa

---

*Este guia é mantido atualizado conforme a evolução do sistema. Última atualização: Janeiro 2025*
