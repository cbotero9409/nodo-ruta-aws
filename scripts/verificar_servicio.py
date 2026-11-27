"""Hace N consultas secuenciales a una URL y guarda la evidencia en un JSON (no es una prueba de carga).
Uso: python3 scripts/verificar_servicio.py [url] --esperadas app1,app2 --salida evidencias/mi_prueba.json
Código de salida: 0 si todas dieron 200 (y se vieron las instancias esperadas), 1 si no."""
import argparse
import json
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
parser.add_argument("url", nargs="?", default="http://127.0.0.1:8080/pedidos")
parser.add_argument("--peticiones", type=int, default=10, help="entre 1 y 100 (por defecto 10)")
parser.add_argument("--esperadas", default="", help="instancias esperadas, separadas por coma (vacío: no se exige ninguna)")
parser.add_argument("--salida", default="evidencias/prueba.json", help="archivo de evidencia; no se sobrescribe uno existente")
args = parser.parse_args()
if not 1 <= args.peticiones <= 100:
    parser.error("use entre 1 y 100 peticiones")
destino = Path(args.salida)
if destino.exists():
    parser.error("la salida ya existe: use otro nombre para conservar la evidencia anterior")


def consultar(n):
    fila = {"consulta": n, "fecha_utc": datetime.now(timezone.utc).isoformat()}
    inicio = time.monotonic()
    try:
        with urllib.request.urlopen(args.url, timeout=5) as r:
            fila["http"] = r.status
            datos = json.loads(r.read())
            fila["instancia"] = datos.get("instancia")
            fila["version"] = datos.get("version", datos.get("version_datos"))
    except urllib.error.HTTPError as e:
        fila.update(http=e.code, error=str(e))
    except (OSError, ValueError) as e:
        fila.update(http=None, error=str(e))
    fila["milisegundos"] = round((time.monotonic() - inicio) * 1000, 2)
    return fila


filas = [consultar(i + 1) for i in range(args.peticiones)]
vistas = sorted({f["instancia"] for f in filas if f.get("instancia") and f.get("http") == 200})
esperadas = sorted({x.strip() for x in args.esperadas.split(",") if x.strip()})
ok = all(f.get("http") == 200 for f in filas) and (not esperadas or vistas == esperadas)
resultado = {"url": args.url, "resultado": "CUMPLE" if ok else "REVISAR",
             "instancias_observadas": vistas, "instancias_esperadas": esperadas, "consultas": filas}
destino.parent.mkdir(parents=True, exist_ok=True)
destino.write_text(json.dumps(resultado, ensure_ascii=False, indent=2), encoding="utf-8")
print(json.dumps({k: v for k, v in resultado.items() if k != "consultas"}, ensure_ascii=False, indent=2))
print("Evidencia guardada en", destino)
sys.exit(0 if ok else 1)
