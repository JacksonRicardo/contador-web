"""Cria a configuração de desenvolvimento sem exibir ou substituir a chave."""
from pathlib import Path
import secrets

root = Path(__file__).resolve().parent.parent
destination = root / ".env"
if not destination.exists():
    sample = (root / ".env.example").read_text(encoding="utf-8")
    destination.write_text(
        sample.replace("DJANGO_SECRET_KEY=\n", f"DJANGO_SECRET_KEY={secrets.token_urlsafe(64)}\n"),
        encoding="utf-8",
    )
    print("Configuração local criada.")
