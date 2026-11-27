#!/usr/bin/env bash
# Despliega la app en la EC2 ya creada con Terraform. Se ejecuta en TU computador, desde esta carpeta.
# Hace: espera a que la EC2 termine de instalar Docker -> copia el proyecto -> escribe las contraseñas
#       (las genera Terraform; viajan por SSH, no se guardan en tu disco) -> levanta los contenedores.
set -euo pipefail
cd "$(dirname "$0")"
CLAVE="${CLAVE:-$HOME/.ssh/nodo-ruta-aws}"
IP="$(terraform output -raw ec2_ip_publica)"
RDS="$(terraform output -raw rds_endpoint)"
SSH=(ssh -i "$CLAVE" -o StrictHostKeyChecking=accept-new "ubuntu@$IP")

echo "1/4 Esperando a que la EC2 termine de instalar (cloud-init)..."
until "${SSH[@]}" "cloud-init status --wait >/dev/null 2>&1; command -v docker >/dev/null" 2>/dev/null; do sleep 10; done

echo "2/4 Copiando el proyecto (sin secretos, estado de Terraform ni evidencias)..."
tar -C .. --exclude=nube --exclude=evidencias --exclude=respaldos --exclude=mi_despliegue/secrets \
    --exclude=__pycache__ -cz . | "${SSH[@]}" "mkdir -p ~/entrega && tar -xz -C ~/entrega"

echo "3/4 Escribiendo contraseñas y variables en la EC2..."
{ terraform output -raw db_admin_password; echo; terraform output -raw db_app_password; echo; } | "${SSH[@]}" "
  cd ~/entrega/mi_despliegue && mkdir -p secrets && read -r A && read -r B &&
  printf '%s\n' \"\$A\" > secrets/db_admin_password.txt && printf '%s\n' \"\$B\" > secrets/db_app_password.txt &&
  chmod 700 secrets && chmod 444 secrets/*.txt
  grep -q NODO_COMPOSE ~/.bashrc || printf '%s\n' 'export DB_HOST=$RDS' 'export NODO_COMPOSE=compose.nube.yaml' >> ~/.bashrc"

echo "4/4 Levantando contenedores..."
"${SSH[@]}" "cd ~/entrega && export DB_HOST=$RDS && docker compose -f mi_despliegue/compose.nube.yaml up -d --build && docker compose -f mi_despliegue/compose.nube.yaml ps"

echo
echo "Listo. Abre el túnel en otra terminal (déjala abierta) y entra a http://127.0.0.1:8081/health :"
echo "ssh -N -i $CLAVE -L 8081:127.0.0.1:8080 ubuntu@$IP"
