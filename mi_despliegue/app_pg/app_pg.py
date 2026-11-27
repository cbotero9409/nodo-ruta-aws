"""Nodo Ruta con PostgreSQL. Mismas rutas y mismo formato de respuesta que app.py,
pero los pedidos se leen de la base de datos en lugar de un archivo JSON."""
import json
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import psycopg

INSTANCE = os.environ.get("INSTANCE_ID", "instancia-ejemplo")


def leer_password():
    """Local: archivo secreto (DB_PASSWORD_FILE). Nube: variable DB_PASSWORD inyectada por el gestor de secretos."""
    if os.environ.get("DB_PASSWORD"):
        return os.environ["DB_PASSWORD"]
    return Path(os.environ["DB_PASSWORD_FILE"]).read_text(encoding="utf-8").strip()


def conexion():
    """Usuario de SOLO LECTURA; la contraseña se lee de un archivo secreto (no va en la imagen)."""
    password = leer_password()
    return psycopg.connect(
        host=os.environ.get("DB_HOST", "db"),
        port=int(os.environ.get("DB_PORT", "5432")),
        dbname=os.environ.get("DB_NAME", "nodo"),
        user=os.environ.get("DB_USER", "nodo_app"),
        password=password,
        connect_timeout=2,
        sslmode=os.environ.get("DB_SSLMODE", "prefer"),   # en la nube: "require"
        options="-c statement_timeout=2000 -c default_transaction_read_only=on",
    )


def leer_datos():
    with conexion() as conn:
        fila = conn.execute("SELECT valor FROM meta WHERE clave = 'version'").fetchone()
        if fila is None:
            raise ValueError("Falta la versión de los datos")
        filas = conn.execute("SELECT id, zona, estado FROM pedidos ORDER BY id").fetchall()
    return {
        "version": fila[0],
        "pedidos": [{"id": i, "zona": z, "estado": e} for i, z, e in filas],
    }


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        route = self.path.split("?", 1)[0]
        if route not in ("/", "/health", "/pedidos"):
            status, response = 404, {"error": "Ruta no disponible", "instancia": INSTANCE}
        else:
            try:
                data = leer_datos()
                status = 200
                if route == "/pedidos":
                    response = {"instancia": INSTANCE, **data}
                elif route == "/health":
                    response = {"estado": "ok", "instancia": INSTANCE, "version_datos": data.get("version")}
                else:
                    response = {"servicio": "Nodo Ruta - caso ficticio", "instancia": INSTANCE, "rutas": ["/health", "/pedidos"]}
            except (psycopg.Error, OSError, ValueError, KeyError):
                status, response = 503, {"estado": "error_datos", "instancia": INSTANCE}
        payload = json.dumps(response, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)


if __name__ == "__main__":
    port = int(os.environ.get("PORT", "8080"))
    print(f"Nodo Ruta (PostgreSQL): {INSTANCE}, puerto {port}", flush=True)
    ThreadingHTTPServer(("0.0.0.0", port), Handler).serve_forever()
