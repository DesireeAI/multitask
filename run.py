#!/usr/bin/env python3
"""
Script para executar a aplicação FastAPI
Facilita a inicialização da aplicação com configurações adequadas
"""

import os
import sys
import uvicorn
from pathlib import Path

def check_env_file():
    """Verifica se o arquivo .env existe"""
    env_file = Path(".env")
    if not env_file.exists():
        print("❌ Arquivo .env não encontrado!")
        print("📝 Crie um arquivo .env na raiz do projeto com as seguintes variáveis:")
        print("""
# Supabase Configuration
SUPABASE_URL=https://your-project.supabase.co
SUPABASE_KEY=your-supabase-anon-key
SUPABASE_JWT_SECRET=your-supabase-jwt-secret

# OpenAI Configuration  
OPENAI_API_KEY=your-openai-api-key

# Evolution API Configuration
EVOLUTION_API_URL=https://your-evolution-api.com
EVOLUTION_ADMIN_API_KEY=your-evolution-admin-key

# Webhook Configuration
WEBHOOK_URL=http://localhost:8000/webhook
        """)
        return False
    return True

def main():
    """Função principal para executar a aplicação"""
    print("🚀 Iniciando aplicação FastAPI...")
    
    # Verifica se o arquivo .env existe
    if not check_env_file():
        sys.exit(1)
    
    # Configurações para desenvolvimento
    config = {
        "app": "main:app",
        "host": "127.0.0.1",
        "port": 8000,
        "reload": True,
        "log_level": "info"
    }
    
    print(f"🌐 Servidor será iniciado em: http://{config['host']}:{config['port']}")
    print(f"📚 Documentação disponível em: http://{config['host']}:{config['port']}/docs")
    print("🔄 Modo reload ativado - alterações no código reiniciarão automaticamente")
    print("⏹️  Para parar o servidor, pressione Ctrl+C")
    print("-" * 60)
    
    try:
        # Inicia o servidor uvicorn
        uvicorn.run(**config)
    except KeyboardInterrupt:
        print("\n👋 Servidor parado pelo usuário")
    except Exception as e:
        print(f"❌ Erro ao iniciar servidor: {e}")
        sys.exit(1)

if __name__ == "__main__":
    main()
