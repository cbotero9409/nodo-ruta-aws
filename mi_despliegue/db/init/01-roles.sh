#!/bin/sh
# Se ejecuta UNA sola vez, al crear el volumen de datos por primera vez.
# Crea el usuario de la aplicación con permisos solo de lectura (mínimo privilegio).
set -e
APP_PW="$(cat /run/secrets/db_app_password)"
psql -v ON_ERROR_STOP=1 -U "$POSTGRES_USER" -d "$POSTGRES_DB" -v app_pw="$APP_PW" <<'SQL'
CREATE ROLE nodo_app LOGIN PASSWORD :'app_pw';
GRANT CONNECT ON DATABASE nodo TO nodo_app;
GRANT USAGE ON SCHEMA public TO nodo_app;
-- Toda tabla que cree nodo_admin (carga inicial o restauración) será legible por la app.
ALTER DEFAULT PRIVILEGES FOR ROLE nodo_admin IN SCHEMA public GRANT SELECT ON TABLES TO nodo_app;
SQL
