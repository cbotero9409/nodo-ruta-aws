# Nodo Ruta — Guía LOCAL

Requisitos: Docker con Compose y Python 3. Todo se ejecuta desde esta carpeta.

## Levantar
```
python3 mi_despliegue/preparar_secretos.py        # una sola vez: crea las contraseñas en mi_despliegue/secrets/
docker compose -f mi_despliegue/compose.yaml up -d --build
docker compose -f mi_despliegue/compose.yaml ps
```
Abrir `http://127.0.0.1:8080/health` → 200 y alternan `app1`/`app2`. Rutas: `/` · `/health` · `/pedidos`.

## Cómo funciona
- `app1` y `app2` (misma imagen) leen PostgreSQL con un usuario **solo lectura**; NGINX reparte y reintenta si una falla.
- `cargar` carga `pedidos.json` solo si la base es nueva. La base vive en un volumen Docker y sobrevive a recrear contenedores.
- Solo se publica el puerto 8080 del proxy, en `127.0.0.1`. La red de la base es interna (sin salida).

## Probar
Automático (I01–I05 e I04b; guarda evidencia en `evidencias/`):
```
python3 mi_despliegue/probar.py
```
Manual: ver tabla de pruebas en [nube/PRUEBAS_NUBE.md](nube/PRUEBAS_NUBE.md) (son las mismas, con `docker compose -f mi_despliegue/compose.yaml`).

## Datos y respaldo
```
python3 scripts/datos_pg.py ver            # versión y número de pedidos
python3 scripts/datos_pg.py respaldar      # respaldo único en respaldos/ (el anterior pasa a respaldos/anteriores/)
python3 scripts/datos_pg.py simular-error  # borra la tabla de pedidos (para I05)
python3 scripts/datos_pg.py restaurar
```

## Apagar
```
docker compose -f mi_despliegue/compose.yaml down
```
**Nunca `down -v`**: borra los datos.
