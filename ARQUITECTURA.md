# Nodo Ruta — Arquitectura (MVP local + despliegue en AWS)

**Modalidad:** contenedores locales con PostgreSQL (demostración) + diseño documentado de la arquitectura equivalente en nube.
**Local:** ver `LOCAL.md`. **Nube:** 1 EC2 (NGINX + 2 contenedores) + RDS PostgreSQL, desplegada y probada en AWS (ver `nube/NUBE.md`); lo que se describe en §4 como mejora (2 EC2 + balanceador + RDS Multi-AZ) **no** se implementó. Una demostración local **no** prueba tolerancia al fallo de un computador ni de un centro de datos.

## 1. Arquitectura del MVP local

```
 Cliente (navegador / curl)
        │  http://127.0.0.1:8080        ← único puerto publicado, solo loopback
        ▼
 ┌─ red "web" ───────────────────────────┐
 │  proxy (NGINX 1.28) — reparte y reintenta
 │     ├──► app1 :8080 ┐  misma imagen (nodo-ruta:pg)
 │     └──► app2 :8080 ┘  usuario de BD de SOLO LECTURA
 └──────────────┬────────────────────────┘
                │ red "datos" (interna: sin Internet ni acceso desde el proxy)
                ▼
        db  PostgreSQL 17  ──►  volumen Docker "pgdata"  (tablas: meta, pedidos)
                ▲
   cargar (una sola vez: pedidos.json → base, solo si la base es nueva)

 respaldos/pg_respaldo.sql + .sha256   ← respaldo vigente (el anterior se archiva en respaldos/anteriores/)
```

| Pieza | Qué hace | Decisión y motivo |
|---|---|---|
| Acceso público | `127.0.0.1:8080` → proxy | Solo el proxy se publica: un punto de entrada y menor superficie expuesta. |
| Proxy NGINX | Balancea entre app1/app2 y reintenta | Reintenta ante error, timeout, 502/503/504 (detección **pasiva**). |
| Instancias | `app1`, `app2` (misma imagen `nodo-ruta:pg`) | Cada respuesta incluye `instancia`; el proxy añade la cabecera `X-Upstream`. |
| Datos | **PostgreSQL 17** (servicio `db`), tablas `meta` (versión) y `pedidos`, en el volumen `pgdata` | Los datos viven fuera del contenedor y sobreviven a recrearlo o a `down`. `pedidos.json` queda solo como origen de la carga inicial. |
| Acceso a datos | Usuario `nodo_app` (solo `SELECT`) para las apps; `nodo_admin` para carga y respaldo | Mínimo privilegio: una app comprometida no puede borrar ni modificar pedidos (probado: `permission denied`). |
| Secretos | Archivos en `mi_despliegue/secrets/` montados como *secrets* de Docker | Las contraseñas no están en la imagen, ni en el compose, ni en variables visibles. Se generan con `preparar_secretos.py`. |
| Respaldo | `scripts/datos_pg.py respaldar` → volcado `pg_dump` vigente en `respaldos/pg_respaldo.sql` + SHA-256; al respaldar de nuevo, el anterior se archiva en `respaldos/anteriores/` con su fecha | La restauración valida la huella y se aplica en **una sola transacción** (o se restaura todo o no cambia nada). |
| Salud | `/health` (apps), `/nginx-health` (proxy), `pg_isready` (base) | `/health` valida que la app pueda leer versión y pedidos de la base. Las apps solo arrancan con la base sana y la carga terminada. |
| Observación | `docker compose logs`, `X-Upstream`, log del proxy | El log del proxy relaciona petición, código y upstream que atendió. |

## 2. Cambios propios respecto a la ayuda opcional

1. **Datos en PostgreSQL** (volumen `pgdata`) en lugar de un archivo montado. `app.py` original no se modificó: se creó `app_pg/app_pg.py`, con las mismas rutas y el mismo formato de respuesta.
2. **Carga inicial idempotente** (`cargar`): solo carga si la base es nueva. Si ya existe, no toca nada, de modo que no "cura" una tabla dañada ni pisa datos restaurados.
3. **Mínimo privilegio y secretos:** usuario de solo lectura para las apps, contraseñas aleatorias en *secrets* de Docker.
4. **Redes separadas:** `web` (proxy ↔ apps) y `datos` (apps ↔ base, `internal`). El proxy no puede ver la base y la base no publica puertos.
5. **Endurecimiento:** contenedores `read_only`, `cap_drop: ALL` (solo las capacidades mínimas en NGINX y PostgreSQL), `no-new-privileges`, límites de memoria y procesos, usuario no root en la app.
6. `restart: unless-stopped`, rotación de logs (5 MB × 3) y healthcheck propio del proxy.
7. **Rutas restringidas** en NGINX: solo `/`, `/health`, `/pedidos`.
8. **`datos_pg.py` y `probar.py`:** respaldo/restauración sobre PostgreSQL y pruebas repetibles con evidencia JSON y tiempos.

## 3. Puntos únicos de fallo y mejora propuesta

| Punto único de fallo | Efecto | Mejora propuesta |
|---|---|---|
| El computador (todo corre en uno) | Cae todo. | Instancias en ≥2 zonas de disponibilidad en nube. |
| Proxy NGINX (una sola copia) | Sin acceso aunque las apps vivan. | Balanceador gestionado por el proveedor. |
| Base de datos PostgreSQL (una sola instancia y un solo volumen) | Si cae, las dos apps responden 503; si se pierde o daña la tabla, afecta a **ambas** instancias (probado en I05). | Base gestionada con réplica en otra zona, copias automáticas y restauración a un punto en el tiempo. |
| Respaldos en el mismo disco (y el volumen, también) | Se pierden junto con el computador. El historial en `anteriores/` crece sin límite y está en el mismo disco. | Respaldos en almacenamiento de objetos separado, con versionado y retención. |
| Detección pasiva de fallos | La 1.ª petición a una instancia caída espera hasta 1 s (observado). | Chequeo activo de `/health` en el balanceador gestionado. |

## 4. Diseño robusto en nube (mejora propuesta, **no implementada**; lo desplegado está en `nube/NUBE.md`)

Proveedor: **por decidir** según los accesos educativos disponibles. Componentes genéricos:

- **Balanceador HTTP(S) gestionado** como acceso público; HTTPS con certificado gestionado por el proveedor.
- **Servicio de contenedores gestionado** con ≥2 instancias en zonas distintas; reinicio y chequeo de salud activos.
- **Base de datos PostgreSQL gestionada** con réplica en otra zona y copias automáticas, no accesible desde Internet, separada de las instancias.
- **Almacenamiento de objetos** para respaldos, en otra cuenta o región si es posible.
- **Registro de imágenes privado** y **logs/métricas centralizados**.
- **Permisos:** identidades de servicio con mínimo privilegio (la app solo lee la base; solo el proceso de respaldo escribe respaldos); sin secretos en la imagen ni en el repositorio; sin acceso público directo a las instancias.

**Factores de consumo que podrían generar costo** (sin cifras; no se inventan precios): horas de cómputo por instancia, balanceador y tráfico saliente, base de datos gestionada (cómputo, almacenamiento, réplica), respaldos (incluida su retención), registro de imágenes, ingesta y retención de logs/métricas, certificados y DNS si aplican.

## 5. Qué se probó y qué es solo diseño

| Probado en local | Solo diseño / no verificado |
|---|---|
| Balanceo entre 2 instancias (I01) | Despliegue en nube, HTTPS, permisos reales |
| Caída y recuperación de una instancia (I02, I03) | Tolerancia a fallo del computador o de zona |
| Persistencia al recrear la app (I04), recrear PostgreSQL (I04b) y tras `down`/`up` | Réplica de la base entre equipos o zonas |
| Respaldo `pg_dump`, pérdida de la tabla y restauración con huella (I05) | Respaldo en ubicación remota |
| Reinicio automático de un proceso que cae solo (contenedor desechable) | Reinicio automático **de app1** ante caída real (no se pudo simular, ver evidencias) |

## 6. Recrear y recuperar (procedimiento)

Desde la raíz del paquete:

```
python mi_despliegue/preparar_secretos.py        # una sola vez: crea las contraseñas
docker compose -f mi_despliegue/compose.yaml up -d --build
python mi_despliegue/probar.py                   # ejecuta I01–I05 y I04b; guarda evidencias/mvp_<fecha>_*.json
docker compose -f mi_despliegue/compose.yaml down
```

Respaldar: `python scripts/datos_pg.py respaldar` (archiva el anterior en `respaldos/anteriores/`).
Recuperar datos: `python scripts/datos_pg.py restaurar` (usa `respaldos/pg_respaldo.sql`).
Ver el estado de los datos: `python scripts/datos_pg.py ver`.

**Cuidado:** `docker compose down` conserva los datos (volumen). `docker compose down -v` **borra el volumen y todos los datos**; solo se recuperan desde `respaldos/`.
Si el puerto 8080 está ocupado, detener el lanzador local o el compose de `ayuda_opcional`.
