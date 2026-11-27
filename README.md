# Nodo Ruta

**Proyecto personal de práctica en infraestructura y nube:** un servicio de consulta de pedidos con **dos instancias detrás de NGINX** y datos en **PostgreSQL**, que corre en local con Docker Compose y en **AWS (EC2 + RDS)** creado con **Terraform**.
Demuestra tolerancia al fallo de la aplicación, datos fuera de los contenedores, respaldo y restauración, y pruebas con evidencia. **No** demuestra tolerancia al fallo del servidor: en AWS las dos instancias son contenedores de una misma EC2 y RDS es de una sola zona (la mejora está descrita en [ARQUITECTURA.md](ARQUITECTURA.md)).

Proyecto de estudio: se prioriza lo simple, con valores por defecto y bajo costo.

## Dos formas de ejecutarlo

| | **Local** (en tu computador) | **Nube** (AWS) |
|---|---|---|
| Qué es | 5 contenedores: db, cargar, app1, app2, proxy | 1 EC2 (NGINX + app1 + app2) + RDS PostgreSQL aparte |
| Costo | 0 | ≈ 0,04 USD por hora encendido |
| Guía | [LOCAL.md](LOCAL.md) | [nube/NUBE.md](nube/NUBE.md) |
| Pruebas | `python3 mi_despliegue/probar.py` | [nube/PRUEBAS_NUBE.md](nube/PRUEBAS_NUBE.md) |
| Archivo Compose | `mi_despliegue/compose.yaml` | `mi_despliegue/compose.nube.yaml` |
| Infraestructura | — | `nube/` (Terraform) |

## Carpetas
| Ruta | Para qué |
|---|---|
| `mi_despliegue/` | **Compartido:** la app (`app_pg/`), NGINX, secretos y pruebas. Contiene los dos Compose |
| `scripts/` | **Compartido:** respaldo/restauración (`datos_pg.py`) y consultas con evidencia (`verificar_servicio.py`) |
| `nube/` | **Solo nube:** Terraform, `desplegar.sh`, `actualizar_ip.sh`, guía y pruebas de AWS |
| `evidencias/local/`, `evidencias/nube/` | Resultados de las pruebas, separados por entorno |
| `ARQUITECTURA.md`, `EVIDENCIAS.md` | Diseño, límites y bitácora de pruebas |
| `pedidos.json` | Datos de ejemplo (ficticios): `datos-v1`, 6 pedidos |
| `.github/workflows/ci.yml` | CI: valida Terraform y Compose, y ejecuta las pruebas locales |

## Estado
- **Local:** I01–I05 e I04b cumplen.
- **Nube (AWS):** I01–I05, I04b, I07 e I08 cumplen. **I06** (otra persona repite el despliegue) no se realizó.
- Limitaciones declaradas en [nube/NUBE.md](nube/NUBE.md) §5.
