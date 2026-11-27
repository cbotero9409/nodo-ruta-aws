"""Pruebas repetibles del MVP Nodo Ruta (I01-I05 y I04b). Ejecutar desde la raíz del paquete:
    python mi_despliegue/probar.py
Requiere el despliegue levantado y data/pedidos.json con la versión original. Guarda evidencia
en evidencias/mvp_<fecha>_*.json y un resumen con tiempos. Cada ejecución usa nombres nuevos."""
import datetime, json, os, subprocess, sys, time, urllib.error, urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
COMPOSE = ["docker", "compose", "-f", str(ROOT / "mi_despliegue" / os.environ.get("NODO_COMPOSE", "compose.yaml"))]
BASE = os.environ.get("URL_BASE", "http://127.0.0.1:8080")
TAG = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
EV = ROOT / "evidencias"
EV.mkdir(exist_ok=True)
esperado = json.loads((ROOT / "pedidos.json").read_text(encoding="utf-8"))
resumen = []

def get(ruta):
    """(http, json|None). Nunca lanza: los errores de red se devuelven como http=None."""
    try:
        with urllib.request.urlopen(BASE + ruta, timeout=5) as r:
            return r.status, json.loads(r.read())
    except urllib.error.HTTPError as e:
        try: return e.code, json.loads(e.read())
        except ValueError: return e.code, None
    except (OSError, ValueError):
        return None, None

def sh(cmd):
    return subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True)

def esperar(cond, limite=90, paso=0.25):
    t0 = time.monotonic()
    while time.monotonic() - t0 < limite:
        if cond(): return round(time.monotonic() - t0, 2)
        time.sleep(paso)
    return None

def consultas(n, pausa=0.0, ruta="/pedidos"):
    filas = []
    for i in range(n):
        t = time.monotonic(); c, d = get(ruta)
        filas.append({"n": i + 1, "http": c, "instancia": (d or {}).get("instancia"),
                      "version": (d or {}).get("version", (d or {}).get("version_datos")),
                      "ms": round((time.monotonic() - t) * 1000, 1)})
        time.sleep(pausa)
    return filas

def instancias(filas):
    return sorted({f["instancia"] for f in filas if f["http"] == 200 and f["instancia"]})

def registrar(id_, objetivo, estado, detalle):
    fila = {"id": id_, "objetivo": objetivo, "estado": estado, **detalle}
    resumen.append(fila)
    (EV / f"mvp_{TAG}_{id_}.json").write_text(json.dumps(fila, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"[{estado:9}] {id_} {objetivo} {json.dumps(detalle, ensure_ascii=False)[:300]}")

def asegurar_estado_inicial():
    c, d = get("/health")
    if c != 200 or d.get("version_datos") != esperado["version"]:
        sys.exit("Estado inicial incorrecto: levante el despliegue y restaure data/pedidos.json (version %s)." % esperado["version"])

def sano_pg():
    c, d = get("/pedidos")
    return c == 200 and d["version"] == esperado["version"] and d["pedidos"] == esperado["pedidos"]

asegurar_estado_inicial()

# I01 — acceso común, ambas instancias
f = consultas(10)
ok = all(x["http"] == 200 for x in f) and instancias(f) == ["app1", "app2"]
registrar("I01", "Consultar por el acceso común y ver app1 y app2", "CUMPLE" if ok else "NO CUMPLE",
          {"instancias": instancias(f), "codigos": sorted({x["http"] for x in f if x["http"]}), "consultas": f})

# I02 — detener app1
t_stop = time.monotonic(); sh(COMPOSE + ["stop", "app1"]); t_stop_fin = round(time.monotonic() - t_stop, 2)
f = consultas(20, pausa=0.25)
errores = [x for x in f if x["http"] != 200]
ok = instancias(f) == ["app2"] and not errores
registrar("I02", "Detener app1 y consultar por app2", "CUMPLE" if ok else ("PARCIAL" if instancias(f) == ["app2"] else "NO CUMPLE"),
          {"segundos_en_detener": t_stop_fin, "instancias": instancias(f), "errores_observados": len(errores),
           "nota": "El proxy reintenta en la otra instancia (proxy_next_upstream), por eso el cliente puede no ver errores.",
           "consultas": f})

# I03 — recuperar app1
t0 = time.monotonic(); sh(COMPOSE + ["start", "app1"])
seg = esperar(lambda: instancias(consultas(4)) == ["app1", "app2"], limite=90, paso=0.5)
registrar("I03", "Recuperar app1 y ver ambas instancias", "CUMPLE" if seg is not None else "NO CUMPLE",
          {"segundos_hasta_ver_ambas": seg})

# I04 — recrear app1, datos conservados
t0 = time.monotonic(); r = sh(COMPOSE + ["up", "-d", "--force-recreate", "app1"])
seg = esperar(lambda: instancias(consultas(4)) == ["app1", "app2"], limite=90, paso=0.5)
c, d = get("/pedidos")
ok = seg is not None and d is not None and d["version"] == esperado["version"] and d["pedidos"] == esperado["pedidos"]
registrar("I04", "Recrear app1 y comprobar que conserva los datos externos", "CUMPLE" if ok else "NO CUMPLE",
          {"segundos_hasta_ver_ambas": seg, "version": (d or {}).get("version"), "pedidos": len((d or {}).get("pedidos", []))})

if os.environ.get("DB_HOST"):
    print("[no aplica] I04b: la base es externa (RDS); reinicie la base desde la consola de AWS y repita /pedidos")
else:
    # I04b — recrear la base de datos (PostgreSQL) y comprobar que los datos siguen en el volumen
    sh(COMPOSE + ["up", "-d", "--force-recreate", "--no-deps", "db"])
    seg = esperar(lambda: sano_pg(), limite=120, paso=0.5)
    c, d = get("/pedidos")
    ok = seg is not None and d is not None and d["version"] == esperado["version"] and d["pedidos"] == esperado["pedidos"]
    registrar("I04b", "Recrear el contenedor de PostgreSQL y conservar los datos (volumen)", "CUMPLE" if ok else "NO CUMPLE",
              {"segundos_hasta_datos_correctos": seg, "nota": "Se mide desde que termina el comando de recrear; el volumen conserva los datos (PostgreSQL no reinicializa).", "version": (d or {}).get("version"), "pedidos": len((d or {}).get("pedidos", []))})

# I05 — respaldo, alteración, restauración
r = sh([sys.executable, "scripts/datos_pg.py", "respaldar"])
ruta_resp = r.stdout.strip().splitlines()[0].split(": ", 1)[-1] if r.returncode == 0 else None
sh([sys.executable, "scripts/datos_pg.py", "simular-error"])
c_h, _ = get("/health"); c_p, _ = get("/pedidos")
t0 = time.monotonic()
r = sh([sys.executable, "scripts/datos_pg.py", "restaurar"])
def sano():
    c, d = get("/pedidos")
    return c == 200 and d["version"] == esperado["version"] and d["pedidos"] == esperado["pedidos"]
seg = esperar(sano, limite=30, paso=0.1)
ok = bool(ruta_resp) and c_h in (502, 503) and c_p in (502, 503) and seg is not None
registrar("I05", "Alterar datos, ver 503, restaurar y comprobar contenido", "CUMPLE" if ok else "NO CUMPLE",
          {"respaldo": ruta_resp, "health_con_datos_corruptos": c_h, "pedidos_con_datos_corruptos": c_p,
           "segundos_de_restauracion_hasta_200_correcto": seg,
           "nota": "Fallo de datos compartido: la 2.ª instancia no lo evita. /pedidos puede dar 502 (NGINX aparta ambas instancias tras el primer 503, fail_timeout=5s) y esa ventana alarga la recuperación visible."})

salida = EV / f"mvp_{TAG}_RESUMEN.json"
salida.write_text(json.dumps(resumen, ensure_ascii=False, indent=2), encoding="utf-8")
print("\nResumen guardado en", salida.relative_to(ROOT))
sys.exit(0 if all(x["estado"] == "CUMPLE" for x in resumen) else 1)
