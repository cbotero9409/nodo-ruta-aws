"""Genera contraseñas aleatorias para PostgreSQL en mi_despliegue/secrets/ (una sola vez).
No sobrescribe archivos existentes. Esas contraseñas NO deben subirse a un repositorio."""
import secrets
from pathlib import Path

carpeta = Path(__file__).resolve().parent / "secrets"
carpeta.mkdir(mode=0o700, exist_ok=True)
for nombre in ("db_admin_password.txt", "db_app_password.txt"):
    destino = carpeta / nombre
    if destino.exists():
        print("Ya existe, no se toca:", destino.name)
        continue
    destino.write_text(secrets.token_urlsafe(24) + "\n", encoding="utf-8")
    # Lectura para el usuario del contenedor (no es root); la carpeta sigue siendo privada (700).
    destino.chmod(0o444)
    print("Creado:", destino.name)
(carpeta / ".gitignore").write_text("*\n!.gitignore\n", encoding="utf-8")
