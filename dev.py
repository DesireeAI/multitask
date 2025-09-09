#!/usr/bin/env python3
"""
Script de desenvolvimento rápido - ignora validação de .env para testes
⚠️  APENAS PARA DESENVOLVIMENTO/TESTES LOCAIS
"""

import os
import uvicorn

# Define variáveis de ambiente mínimas para desenvolvimento
os.environ.setdefault("SUPABASE_URL", "http://localhost:54321")
os.environ.setdefault("SUPABASE_KEY", "dev-key")
os.environ.setdefault("SUPABASE_JWT_SECRET", "dev-secret")
os.environ.setdefault("OPENAI_API_KEY", "dev-openai-key")
os.environ.setdefault("EVOLUTION_ADMIN_API_KEY", "dev-evolution-key")
os.environ.setdefault("EVOLUTION_API_URL", "http://localhost:8080")
os.environ.setdefault("WEBHOOK_URL", "http://localhost:8000/webhook")

if __name__ == "__main__":
    print("🧪 Modo DESENVOLVIMENTO - usando valores fictícios")
    print("⚠️  Para produção, configure o arquivo .env corretamente")
    print("🌐 Servidor: http://127.0.0.1:8000")
    print("📚 Docs: http://127.0.0.1:8000/docs")
    print("-" * 50)
    
    uvicorn.run(
        "main:app",
        host="127.0.0.1",
        port=8000,
        reload=True,
        log_level="info"
    )
