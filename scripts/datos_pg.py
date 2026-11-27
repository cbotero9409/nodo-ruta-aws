"""Respaldo y restauración de los datos de Nodo Ruta en PostgreSQL (despliegue mi_despliegue).
Misma interfaz que datos.py. Requiere el servicio 'db' en marcha.
    python scripts/datos_pg.py ver | respaldar | simular-error | restaurar
El respaldo vigente es respaldos/pg_respaldo.sql (+ su huella .sha256); 'restaurar' lo usa por defecto.
Cada 'respaldar' archiva el anterior en respaldos/anteriores/ (con la fecha en que se creó) antes de reemplazarlo.
Todo vive FUERA de la base y de los contenedores."""
import argparse, datetime, hashlib, os, subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
COMPOSE = ["docker", "compose", "-f", str(ROOT / "mi_despliegue/compose.yaml")]
USUARIO, BASE = "nodo_admin", "nodo"
EXTERNA = bool(os.environ.get("DB_HOST"))  # base externa (RDS): se usan psql/pg_dump instalados en esta máquina


def digest(p): return hashlib.sha256(p.read_bytes()).hexdigest()
RESPALDO = ROOT / "respaldos" / "pg_respaldo.sql"
ANTERIORES = ROOT / "respaldos" / "anteriores"


def inside(p, parent):
    p = p.resolve()
    if p == parent.resolve() or parent.resolve() not in p.parents:
        raise ValueError("La ruta debe estar dentro de " + str(parent))
    return p


def en_db(*args, entrada=None):
    env = None
    if EXTERNA:
        cmd = list(args)
        pw = (ROOT / "mi_despliegue/secrets/db_admin_password.txt").read_text(encoding="utf-8").strip()
        env = {**os.environ, "PGHOST": os.environ["DB_HOST"], "PGPORT": os.environ.get("DB_PORT", "5432"),
               "PGPASSWORD": pw, "PGSSLMODE": os.environ.get("DB_SSLMODE", "require")}
    else:
        cmd = COMPOSE + ["exec", "-T", "db", *args]
    try:
        r = subprocess.run(cmd, cwd=ROOT, input=entrada, capture_output=True, env=env)
    except FileNotFoundError:
        raise ValueError("Falta el cliente de PostgreSQL. Instálelo con: sudo apt install -y postgresql-client")
    if r.returncode != 0:
        raise ValueError("Falló el comando en la base: " + r.stderr.decode("utf-8", "replace").strip()[-300:])
    return r.stdout


def sql(consulta):
    return en_db("psql", "-U", USUARIO, "-d", BASE, "-v", "ON_ERROR_STOP=1", "-At", "-c", consulta).decode().strip()


def estado():
    """Devuelve (version, cantidad de pedidos) o lanza ValueError si los datos no son válidos."""
    version = sql("SELECT valor FROM meta WHERE clave = 'version'")
    cantidad = int(sql("SELECT count(*) FROM pedidos"))
    if not version or cantidad == 0:
        raise ValueError("La base no tiene versión o no tiene pedidos")
    return version, cantidad


parser = argparse.ArgumentParser(description="Ver, respaldar, alterar y restaurar los datos en PostgreSQL.")
parser.add_argument("accion", choices=["ver", "respaldar", "simular-error", "restaurar"])
parser.add_argument("--respaldo", help="Opcional: otro .sql dentro de respaldos (por defecto respaldos/pg_respaldo.sql)")
args = parser.parse_args()
try:
    if args.accion == "ver":
        version, n = estado()
        print(f"version={version} pedidos={n}")
    elif args.accion == "respaldar":
        estado()  # no respalda datos inválidos
        volcado = en_db("pg_dump", "-U", USUARIO, "-d", BASE, "--clean", "--if-exists", "--no-owner", "--no-privileges")
        target = inside(RESPALDO, ROOT / "respaldos")
        target.parent.mkdir(exist_ok=True)
        # Se escribe aparte y se renombra al final: un fallo a medias nunca deja un respaldo roto.
        tmp = target.with_suffix(".sql.tmp")
        tmp.write_bytes(volcado)
        huella = digest(tmp)
        archivado = None
        if target.is_file():
            # El respaldo vigente pasa a "anteriores", nombrado con la fecha en que se creó.
            ANTERIORES.mkdir(exist_ok=True)
            fecha = datetime.datetime.fromtimestamp(target.stat().st_mtime).strftime("%Y%m%d_%H%M%S")
            archivado = ANTERIORES / ("pg_" + fecha + ".sql")
            n = 1
            while archivado.exists():  # dos respaldos en el mismo segundo: no se pisan
                archivado = ANTERIORES / ("pg_" + fecha + "_" + str(n) + ".sql"); n += 1
            os.replace(target, archivado)
            if target.with_suffix(".sha256").is_file():
                os.replace(target.with_suffix(".sha256"), archivado.with_suffix(".sha256"))
        os.replace(tmp, target)
        target.with_suffix(".sha256").write_text(huella, encoding="utf-8")
        print("Respaldo creado: " + str(target.relative_to(ROOT)))
        if archivado: print("Respaldo anterior archivado en: " + str(archivado.relative_to(ROOT)))
    elif args.accion == "simular-error":
        sql("DROP TABLE pedidos")
        print("Se eliminó la tabla pedidos. /health debe devolver 503 hasta restaurar.")
    elif args.accion == "restaurar":
        source = inside(ROOT / args.respaldo if args.respaldo else RESPALDO, ROOT / "respaldos")
        if not source.is_file(): raise ValueError("No hay respaldo. Ejecute primero: python scripts/datos_pg.py respaldar")
        if source.suffix != ".sql": raise ValueError("Seleccione el archivo .sql del respaldo")
        if digest(source) != source.with_suffix(".sha256").read_text(encoding="utf-8").strip():
            raise ValueError("El respaldo no coincide con su huella de integridad")
        contenido = source.read_bytes()
        if b"CREATE TABLE public.pedidos" not in contenido or b"CREATE TABLE public.meta" not in contenido:
            raise ValueError("El respaldo no contiene las tablas esperadas")
        # Una sola transacción: o se restaura todo o no cambia nada.
        en_db("psql", "-U", USUARIO, "-d", BASE, "-v", "ON_ERROR_STOP=1", "--single-transaction", "-q", "-f", "-", entrada=contenido)
        version, n = estado()
        print(f"Datos restaurados: version={version} pedidos={n}. Verifique /health y /pedidos.")
except (ValueError, OSError) as e:
    parser.exit(1, "No se realizó la operación: " + str(e) + "\n")
