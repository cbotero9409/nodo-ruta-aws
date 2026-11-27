# Nodo Ruta

Servicio de consulta de pedidos (caso ficticio del reto EstudIA): **2 instancias** (`app1`, `app2`) detrás de **NGINX**, con los datos en **PostgreSQL**, todo en Docker. Proyecto de estudio: simple, valores por defecto, bajo costo.

Se puede ejecutar de dos formas:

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
| `scripts/` | **Compartido:** respaldo/restauración (`datos_pg.py`) y diez consultas con evidencia (`verificar_servicio.py`) |
| `nube/` | **Solo nube:** Terraform, `desplegar.sh`, `actualizar_ip.sh`, guía y pruebas de AWS |
| `evidencias/local/`, `evidencias/nube/` | Resultados de las pruebas, separados por entorno |
| `ARQUITECTURA.md`, `EVIDENCIAS_EQUIPO.md` | Documentos de entrega del reto |
| `pedidos.json` | Datos de origen (`datos-v1`, 6 pedidos) |

Los materiales originales del reto (PDF, guía, `app.py`) están fuera de esta carpeta, en `../reto_original/`.

## Estado
- **Local:** I01–I05 e I04b cumplen.
- **Nube (AWS):** I01–I05, I04b, I07 e I08 cumplen. **I06** (otra persona repite el despliegue) queda pendiente.
- Limitaciones declaradas en [nube/NUBE.md](nube/NUBE.md) §5.
