"""Carga inicial de pedidos.json en PostgreSQL. Se ejecuta una vez por el servicio 'cargar'.
Solo carga si la base es nueva (no existe la tabla meta). Si ya existe, NO toca nada: así no
"cura" por sorpresa una tabla dañada ni pisa datos restaurados o modificados."""
import json
import os
import sys
from pathlib import Path

import psycopg
from psycopg import sql

ORIGEN = Path(os.environ.get("PEDIDOS_JSON", "/data/pedidos.json"))
password = os.environ.get("DB_PASSWORD") or Path(os.environ["DB_PASSWORD_FILE"]).read_text(encoding="utf-8").strip()

datos = json.loads(ORIGEN.read_text(encoding="utf-8"))
if not isinstance(datos, dict) or not isinstance(datos.get("pedidos"), list) or not datos.get("version"):
    sys.exit("pedidos.json no tiene el formato esperado (version y lista pedidos)")

with psycopg.connect(
    host=os.environ.get("DB_HOST", "db"),
    dbname=os.environ.get("DB_NAME", "nodo"),
    user=os.environ.get("DB_USER", "nodo_admin"),
    password=password,
    connect_timeout=5,
    sslmode=os.environ.get("DB_SSLMODE", "prefer"),
) as conn:
    if conn.execute("SELECT to_regclass('public.meta')").fetchone()[0] is not None:
        print("La base ya está inicializada: no se carga nada.", flush=True)
        sys.exit(0)
    app_pw_file = os.environ.get("DB_APP_PASSWORD_FILE")
    if app_pw_file:  # nube: RDS no ejecuta db/init/01-roles.sh, así que la carga crea el usuario de solo lectura
        base, admin = os.environ.get("DB_NAME", "nodo"), os.environ.get("DB_USER", "nodo_admin")
        if conn.execute("SELECT 1 FROM pg_roles WHERE rolname = 'nodo_app'").fetchone() is None:
            conn.execute(sql.SQL("CREATE ROLE nodo_app LOGIN PASSWORD {}").format(
                sql.Literal(Path(app_pw_file).read_text(encoding="utf-8").strip())))
        conn.execute(sql.SQL("GRANT CONNECT ON DATABASE {} TO nodo_app").format(sql.Identifier(base)))
        conn.execute("GRANT USAGE ON SCHEMA public TO nodo_app")
        conn.execute(sql.SQL("ALTER DEFAULT PRIVILEGES FOR ROLE {} IN SCHEMA public GRANT SELECT ON TABLES TO nodo_app").format(sql.Identifier(admin)))
    conn.execute("CREATE TABLE meta (clave text PRIMARY KEY, valor text NOT NULL)")
    conn.execute("CREATE TABLE pedidos (id text PRIMARY KEY, zona text NOT NULL, estado text NOT NULL)")
    for p in datos["pedidos"]:
        conn.execute("INSERT INTO pedidos (id, zona, estado) VALUES (%s, %s, %s)", (p["id"], p["zona"], p["estado"]))
    conn.execute("INSERT INTO meta (clave, valor) VALUES ('version', %s)", (datos["version"],))
    # al salir del 'with' se confirma toda la carga en una sola transacción
print(f"Carga inicial: {len(datos['pedidos'])} pedidos, version {datos['version']}", flush=True)
