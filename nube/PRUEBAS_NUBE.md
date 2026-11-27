# Pruebas en AWS (EC2 + RDS)

**Resultado:** todas las pruebas de esta lista se ejecutaron en AWS y funcionaron, salvo **I06**, que queda pendiente (otra persona).
Evidencia en `../evidencias/nube/`.

**Dónde (dos terminales, ver `NUBE.md` §0):** el túnel y el navegador van en **tu portátil**; los comandos `dc` y `python3 ...` van en una segunda terminal **dentro de la EC2**. Abre el túnel (el que imprime `desplegar.sh`, o `terraform output tunel` desde `nube/`) y usa `http://127.0.0.1:8081` (en adelante `URL`). Los comandos `dc` y `python3 ...` van **dentro de la EC2** (`terraform output ssh`, luego `cd ~/entrega`):
```
alias dc='docker compose -f mi_despliegue/compose.nube.yaml'
```
Cada `--salida` con nombre nuevo.

**Estado inicial:** `dc ps` con apps y proxy *healthy* · `URL/health` → 200 y `datos-v1` · `python3 scripts/datos_pg.py ver` → `pedidos=6`.

| ID | Qué se hace | Resultado esperado |
|---|---|---|
| **I01** Ver las dos instancias | Recargar `URL/health`. Evidencia: `python3 scripts/verificar_servicio.py --esperadas app1,app2 --salida evidencias/nube_i01.json` | Siempre 200; alternan `app1` y `app2` |
| **I02** Detener app1 | `dc stop app1`; recargar `URL/health` | Solo `app2`, con 200 (puede haber una respuesta de ≈1 s) |
| **I03** Recuperar app1 | `dc start app1`; recargar | Vuelven las dos en pocos segundos |
| **I04** Recrear y conservar datos | `dc up -d --force-recreate app1`; abrir `URL/pedidos` | `datos-v1` y 6 pedidos |
| **I04b** Reiniciar RDS | Consola → RDS → `nodo-ruta` → Acciones → Reiniciar; recargar `URL/pedidos` | Error breve y luego vuelven los 6 pedidos |
| **I05** Perder datos y restaurar | `python3 scripts/datos_pg.py respaldar` → `simular-error` → ver error en `URL/health` → `restaurar` | Con la tabla borrada, error (502/503). Tras restaurar: 200, `datos-v1`, 6 pedidos |
| **I06** Otra persona | Otra persona crea todo siguiendo solo `NUBE.md` | Funciona sin ayuda; anotar qué instrucciones corregir |
| **I07** Reiniciar la EC2 | Consola → EC2 → Estado de la instancia → Reiniciar; reconectar y `dc ps` | Los contenedores arrancan solos; los datos siguen (están en RDS) |
| **I08** RDS no es público | Desde tu portátil: `timeout 8 bash -c "exec 3<>/dev/tcp/<endpoint-RDS>/5432" && echo CONECTA \|\| echo NO CONECTA` | `NO CONECTA` |

I01–I05 también se lanzan juntas con `python3 mi_despliegue/probar.py` (con la base externa, el paso de recrear la base no aplica: se hace con I04b).

## Cierre
- Marcar cada prueba: **cumple / parcial / no cumple / no realizado**, con el motivo.
- Declarar las limitaciones de `NUBE.md` §5.
- Ejecutar `terraform destroy` y verificarlo (`NUBE.md` §4).
