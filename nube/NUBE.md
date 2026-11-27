# Nodo Ruta — Guía de despliegue en AWS

```
Tu portátil ══SSH (túnel)══► EC2 ─► NGINX ─┬─► app1 ┐
                             (Docker)      └─► app2 ┴─► RDS PostgreSQL (privado)
```
Un solo puerto abierto: **SSH (22) solo desde tu IP**. La app se ve por un túnel SSH; no hay puerto web público. RDS no tiene acceso público.
Todo se crea con **Terraform** (región us-east-2, EC2 t3.micro, RDS db.t3.micro PostgreSQL 16) y se despliega con `desplegar.sh`. Verificado en AWS real.

## 0. Dónde se ejecuta cada comando (léelo primero)
Vas a usar **dos terminales**. Mira el prompt antes de pegar cualquier comando.

| Terminal | Prompt parecido a | Qué se ejecuta aquí |
|---|---|---|
| **A. Tu portátil** | `usuario@mi-equipo:~$` | `terraform`, `actualizar_ip.sh`, `desplegar.sh`, el **túnel**, la prueba I08 |
| **B. Dentro de la EC2** (SSH normal) | `ubuntu@ip-172-...:~$` | `dc ...`, `python3 scripts/datos_pg.py ...`, `docker ps`, `probar.py` |

- **El túnel va siempre en el portátil**, en una terminal aparte que queda abierta. Si lo escribes dentro de la EC2 falla con `Identity file /home/ubuntu/.ssh/... not accessible`, porque tu clave privada solo existe en tu portátil.
- Para entrar a la EC2 (terminal B): `ssh -i ~/.ssh/nodo-ruta-aws ubuntu@<IP-de-la-EC2>`. Para salir y volver al portátil: `exit`.
- La IP de la EC2 cambia cada vez que se crea la infraestructura: `terraform output ec2_ip_publica` (desde `nube/`).

## 1. Requisitos (una vez)
- Cuenta de AWS, **AWS CLI**, **Terraform**, `ssh`, `curl` y `tar`. Docker no hace falta en tu equipo (corre en la EC2).
- Iniciar sesión: `aws login` (o `aws configure`).
- Crear la clave SSH, **solo si no existe** `~/.ssh/nodo-ruta-aws`: `ssh-keygen -t ed25519 -f ~/.ssh/nodo-ruta-aws -N ""` (la privada nunca sale de tu equipo).

## 2. Crear, desplegar y probar
Desde la carpeta `nube/`:
```
terraform init                 # solo la primera vez
./actualizar_ip.sh             # detecta TU IP y ejecuta terraform apply: la primera vez CREA toda la infraestructura (revisa el plan y escribe yes). Tarda ≈10 min por RDS
./desplegar.sh                 # copia el proyecto, escribe contraseñas, levanta los contenedores
```
Abrir el túnel **en el portátil, en una terminal nueva** (el comando lo imprime `desplegar.sh`; parece que no pasa nada, es normal: déjala abierta) y entrar a `http://127.0.0.1:8081/health` → 200, `datos-v1`. El túnel usa el puerto **8081** en tu equipo para no chocar con la versión local (que usa el 8080); la EC2 sigue usando el 8080.
Pruebas: [PRUEBAS_NUBE.md](PRUEBAS_NUBE.md).

## 3. Cambió tu IP (otra red)
SSH deja de responder. Ejecuta de nuevo `./actualizar_ip.sh`: solo cambia la regla de acceso, en segundos.

## 4. Borrar todo
```
terraform destroy
```
Comprobar que no queda nada:
```
aws ec2 describe-instances --region us-east-2 --query 'Reservations[].Instances[?State.Name!=`terminated`].InstanceId'
aws rds describe-db-instances --region us-east-2 --query 'DBInstances[].DBInstanceIdentifier'
aws ec2 describe-volumes --region us-east-2 --query 'Volumes[].VolumeId'
```
No borres `terraform.tfstate` antes del destroy. Ese archivo contiene contraseñas: no se comparte.

## 5. Qué NO demuestra (declararlo en la entrega)
- Las dos instancias son **dos contenedores en una sola EC2**: si la máquina cae, caen ambas.
- RDS es de **una sola zona**: sigue siendo un punto único de fallo, aunque separado de la app.
- Los respaldos de `datos_pg.py` quedan en la EC2 (RDS hace además sus copias automáticas). Sin HTTPS ni balanceador gestionado.
- **Mejora documentada, no implementada:** 2 EC2 en zonas distintas + balanceador (ALB) + RDS Multi-AZ; o ECS/ECR.

## 6. Costo
Unos **0,04 USD por hora** con todo encendido (estimación por precios de lista). Hay una alerta de presupuesto en la cuenta. Apagar con `destroy` al terminar; detener la EC2 no basta.

## 7. Seguridad
- Entrada solo desde tu IP; RDS solo acepta a la EC2; la app usa un usuario de solo lectura.
- Contraseñas generadas por Terraform; nunca van a un repositorio (`.gitignore`).

## 8. Archivos de esta carpeta
`main.tf`, `variables.tf`, `outputs.tf` (infraestructura) · `actualizar_ip.sh` · `desplegar.sh` · `PRUEBAS_NUBE.md`.

## 9. Si usas una IA para desplegar
Puedes pedirle a una IA con acceso a tu terminal que siga esta guía. Mensaje sugerido:

> Lee `README.md` y `nube/NUBE.md` y despliega el proyecto en mi cuenta de AWS siguiendo esa guía. Antes de cada `terraform apply` o `destroy`, muéstrame el plan y pídeme confirmación. No subas ni imprimas contraseñas, `terraform.tfstate` ni la clave privada. Al final, ejecuta las pruebas de `nube/PRUEBAS_NUBE.md` que se puedan hacer por comando y dime cuáles debo hacer yo en la consola.

Lo que **debes hacer tú**, no la IA:
- Iniciar sesión en AWS (`aws login`) y tener la cuenta lista.
- Confirmar cada `apply` y `destroy` (crean costo o borran recursos).
- Que la clave privada SSH quede solo en tu equipo.
