#!/bin/bash

# Script para executar testes E2E do Sistema Multitask
# Sempre usa o ambiente virtual .venv

set -e  # Parar em caso de erro

# Cores para output
GREEN='\033[0;32m'
RED='\033[0;31m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

echo -e "${BLUE}🧪 Sistema de Testes E2E - Multitask${NC}"
echo "========================================"

# Verificar se .venv existe
if [ ! -d ".venv" ]; then
    echo -e "${RED}❌ Ambiente virtual .venv não encontrado!${NC}"
    echo "Execute: python -m venv .venv"
    exit 1
fi

# Ativar ambiente virtual
echo -e "${YELLOW}🔧 Ativando ambiente virtual .venv...${NC}"
source .venv/bin/activate

# Verificar versões
echo -e "${BLUE}📋 Informações do ambiente:${NC}"
echo "Python: $(python --version)"
echo "Pip: $(pip --version | cut -d' ' -f1-2)"
echo "Pytest: $(python -c 'import pytest; print(f"pytest {pytest.__version__}")' 2>/dev/null || echo 'pytest não instalado')"

# Instalar/atualizar dependências se necessário
echo -e "${YELLOW}📦 Verificando dependências...${NC}"
pip install -q pytest pytest-asyncio pytest-mock

# Função para executar testes com relatório
run_tests() {
    local test_pattern="$1"
    local description="$2"
    
    echo -e "\n${BLUE}🚀 Executando: $description${NC}"
    echo "Padrão: $test_pattern"
    echo "----------------------------------------"
    
    if python -m pytest $test_pattern -v --tb=short --color=yes; then
        echo -e "${GREEN}✅ $description - PASSOU${NC}"
        return 0
    else
        echo -e "${RED}❌ $description - FALHOU${NC}"
        return 1
    fi
}

# Executar diferentes conjuntos de testes baseado no argumento
case "${1:-all}" in
    "simple"|"validation")
        run_tests "test/test_e2e_simple_validation.py" "Testes de Validação Simples"
        ;;
    
    "webhook")
        run_tests "test/test_e2e_webhook_flow.py" "Testes de Webhook"
        ;;
    
    "complete"|"full")
        run_tests "test/test_e2e_complete_flow.py" "Testes Completos"
        ;;
    
    "performance"|"perf")
        run_tests "test/test_e2e_performance.py" "Testes de Performance"
        ;;
    
    "appointment")
        run_tests "test/test_appointment_agent.py" "Testes do Agente de Lembretes"
        ;;
    
    "fast")
        echo -e "${YELLOW}⚡ Executando testes rápidos (excluindo performance)...${NC}"
        run_tests "test/ -m 'not slow'" "Testes Rápidos"
        ;;
    
    "slow")
        echo -e "${YELLOW}🐌 Executando apenas testes de performance...${NC}"
        run_tests "test/ -m 'slow'" "Testes de Performance"
        ;;
    
    "e2e")
        echo -e "${YELLOW}🎯 Executando todos os testes E2E...${NC}"
        run_tests "test/ -m 'e2e'" "Testes End-to-End"
        ;;
    
    "coverage"|"cov")
        echo -e "${YELLOW}📊 Executando testes com relatório de cobertura...${NC}"
        pip install -q coverage pytest-cov
        python -m pytest test/ --cov=. --cov-report=html --cov-report=term -v
        echo -e "${GREEN}📈 Relatório de cobertura gerado em htmlcov/index.html${NC}"
        ;;
    
    "all"|"")
        echo -e "${YELLOW}🎯 Executando TODOS os testes...${NC}"
        
        failed_tests=()
        
        run_tests "test/test_e2e_simple_validation.py" "Validação Simples" || failed_tests+=("Validação Simples")
        
        # Só executar outros testes se as dependências estiverem disponíveis
        if python -c "import fastapi" 2>/dev/null; then
            run_tests "test/test_e2e_webhook_flow.py" "Webhook Flow" || failed_tests+=("Webhook Flow")
            run_tests "test/test_e2e_complete_flow.py" "Complete Flow" || failed_tests+=("Complete Flow")
        else
            echo -e "${YELLOW}⚠️  Pulando testes que requerem FastAPI (não instalado)${NC}"
        fi
        
        run_tests "test/test_e2e_performance.py -m 'not slow'" "Performance (rápidos)" || failed_tests+=("Performance")
        
        # Relatório final
        echo -e "\n${BLUE}📋 RELATÓRIO FINAL${NC}"
        echo "=================="
        
        if [ ${#failed_tests[@]} -eq 0 ]; then
            echo -e "${GREEN}🎉 TODOS OS TESTES PASSARAM!${NC}"
            exit 0
        else
            echo -e "${RED}❌ Testes que falharam:${NC}"
            for test in "${failed_tests[@]}"; do
                echo -e "${RED}  - $test${NC}"
            done
            exit 1
        fi
        ;;
    
    "help"|"-h"|"--help")
        echo -e "${BLUE}📚 Uso: ./run_tests.sh [OPÇÃO]${NC}"
        echo ""
        echo "Opções disponíveis:"
        echo "  simple, validation  - Testes de validação básica"
        echo "  webhook            - Testes de processamento de webhook"
        echo "  complete, full     - Testes do fluxo completo"
        echo "  performance, perf  - Testes de performance"
        echo "  appointment        - Testes do agente de lembretes"
        echo "  fast              - Testes rápidos (sem performance)"
        echo "  slow              - Apenas testes de performance"
        echo "  e2e               - Todos os testes E2E"
        echo "  coverage, cov     - Testes com relatório de cobertura"
        echo "  all               - TODOS os testes (padrão)"
        echo "  help              - Esta mensagem"
        echo ""
        echo "Exemplos:"
        echo "  ./run_tests.sh simple    # Testes básicos"
        echo "  ./run_tests.sh fast      # Testes rápidos"
        echo "  ./run_tests.sh coverage  # Com cobertura"
        exit 0
        ;;
    
    *)
        echo -e "${RED}❌ Opção inválida: $1${NC}"
        echo "Use './run_tests.sh help' para ver as opções disponíveis"
        exit 1
        ;;
esac

echo -e "\n${GREEN}✨ Execução concluída!${NC}"
