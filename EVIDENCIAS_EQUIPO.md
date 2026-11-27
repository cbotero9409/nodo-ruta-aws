# Bitácora del equipo — Nodo Ruta (local y AWS)

## Identificación y arquitectura

Equipo e integrantes: [completar]
Fecha y responsables de despliegue, pruebas y documentación: 21 de noviembre de 2026 · [completar responsables]
Modalidad: **contenedores locales con PostgreSQL** y **despliegue en AWS** (1 EC2 + RDS, con Terraform; destruido al terminar)
Punto de acceso e instancias: `http://127.0.0.1:8080` → NGINX → `app1` y `app2`
Ubicación de datos y respaldos: PostgreSQL en el volumen Docker `nodo-ruta-mvp_pgdata` · respaldo vigente `pg_dump` en `respaldos/pg_respaldo.sql` con SHA-256; los anteriores se archivan en `respaldos/anteriores/`
Ayudas utilizadas y cambios propios: se partió de `ayuda_opcional/`; cambios en `ARQUITECTURA.md` §2
Puntos únicos de fallo y mejora propuesta: `ARQUITECTURA.md` §3 y §4

## Resultados con PostgreSQL (última ejecución: `evidencias/local/mvp_20261126_104432_*.json`)

| ID | Objetivo | Resultado | Observado |
|---|---|---|---|
| I01 | Acceso común; ver app1 y app2 | **Cumple** | Respuestas 200; alternan app1 y app2 |
| I02 | Detener app1; consultar | **Cumple** | Solo app2, 0 errores visibles; puede haber 1 petición de ≈1 s. `docker compose stop` tardó ≈10,3 s |
| I03 | Recuperar app1 | **Cumple** | Ambas instancias visibles tras ≈6,1 s |
| I04 | Recrear app1; datos conservados | **Cumple** | Ambas visibles a los ≈5,5 s; `datos-v1` y 6 pedidos idénticos al original |
| I04b | Recrear PostgreSQL; datos conservados | **Cumple** | Datos correctos a los ≈0,5 s de terminar el comando (medido desde ahí). El log de la base indica que reutilizó el volumen |
| I05 | Perder la tabla, ver el error, restaurar | **Cumple** | Con la tabla eliminada, `/health` y `/pedidos` dieron **502**; restauración y 200 con contenido correcto en ≈4,7 s |
| I06 | Repetir con otro integrante | **No realizado** | Pendiente: otro integrante debe seguir `ARQUITECTURA.md` §6 |

Comprobaciones adicionales hechas a mano (no están en `probar.py`):
- `down` y `up` posteriores conservan los datos (volumen `pgdata`); el cargador detecta la base ya inicializada.
- El usuario de la app **no puede escribir**: `DELETE FROM pedidos` → `permission denied`.
- El proxy no resuelve el nombre `db` (redes separadas); las apps sí.
- Solo el proxy publica puerto en el host (`127.0.0.1:8080`); la base no publica ninguno.

Pasos para repetir todo: `python mi_despliegue/probar.py` (estado inicial: despliegue levantado y datos en `datos-v1`).

## Errores encontrados y ajustes (sin ocultarlos)

0. **Limpieza de evidencias:** se conservaron solo la última corrida local (`evidencias/local/`) y la de AWS (`evidencias/nube/`); las corridas anteriores (versión con archivo JSON y primeras pruebas con PostgreSQL, incluida I04b local) se eliminaron.

1. **I05: el código de error depende del estado del proxy, no de los datos.** Con la versión JSON, `/pedidos` dio **502**; con PostgreSQL, en una ejecución `/health` también dio 502 (una ejecución anterior, "No cumple" por criterio mío, que exigía 503 en `/health`) porque la base estuvo caída segundos antes (I04b) y NGINX ya había apartado ambas instancias. El criterio ahora acepta 502 o 503 en ambas rutas. Mecanismo: con `max_fails=1`, tras el primer 503 aparta las dos instancias 5 s (`fail_timeout`) y responde "sin upstream". Es comportamiento real, no un fallo de datos distinto. Consecuencia: **la recuperación visible (≈5,5 s) está dominada por esa ventana de 5 s**, no por la restauración, que es casi inmediata.
2. **I07 (caída abrupta de app1), primera ejecución: "No cumple".** `docker kill` es una parada manual y Docker **no** aplica `restart: unless-stopped` a ello (`app1` quedó en `exited 137`). No pude enviar una señal desde fuera del contenedor (sin privilegios de administrador), así que **no se verificó** el reinicio automático de `app1` ante una caída real. Como comprobación parcial, un contenedor desechable de la misma imagen que termina con error por sí solo sí fue reiniciado por Docker (5 reinicios en 8 s). Se retiró I07 del script; queda como **no realizado** para app1.
3. **Cada `up` de una app vuelve a lanzar la tarea `cargar`**: es inofensiva porque solo carga si la base es nueva (su log lo muestra: "La base ya está inicializada").
4. **Primera petición lenta tras una caída (≈1 s):** consecuencia de la detección pasiva.
5. **`docker compose stop` tarda ≈10 s:** el proceso de Python como PID 1 no atiende SIGTERM y Docker espera 10 s antes de forzar.

## Continuidad

Qué funciona: I01–I05 e I04b verificados en local con PostgreSQL, con evidencia JSON y tiempos.
Qué no se pudo verificar: I06 (otra persona); reinicio automático de app1 ante caída real.
Nube: pruebas I01–I05, I04b, I07 e I08 cumplen en AWS (`nube/PRUEBAS_NUBE.md`, `evidencias/nube/`). Mejora no implementada: `ARQUITECTURA.md` §4.
Mejora priorizada para el encuentro 3:
1. Añadir `init: true` (o manejar SIGTERM) para que las paradas sean inmediatas.
2. Reducir `proxy_connect_timeout` o usar chequeo activo para evitar la petición de ≈1 s.
3. Respaldos fuera del equipo (hoy `respaldos/` está en el mismo disco que el volumen), programados y con política de retención (hoy `anteriores/` crece sin límite).
4. Base con réplica: hoy PostgreSQL es una sola instancia y un solo punto único de fallo.
