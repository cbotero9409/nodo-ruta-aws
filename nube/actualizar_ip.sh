#!/usr/bin/env bash
# Pone TU IP PÚBLICA ACTUAL en la regla de acceso SSH de la EC2 (en AWS).
# Ejecutar desde esta carpeta, en el portátil desde el que vas a conectarte, con la sesión de AWS iniciada.
# Muestra el cambio y pide confirmación. Si la infraestructura aún no existe, esto la crearía:
# revisa siempre el plan antes de escribir "yes".
set -euo pipefail
cd "$(dirname "$0")"
IP="$(curl -fsS https://checkip.amazonaws.com | tr -d '[:space:]')"
[[ "$IP" =~ ^([0-9]{1,3}\.){3}[0-9]{1,3}$ ]] || { echo "No pude obtener tu IP pública" >&2; exit 1; }
echo "Tu IP pública actual: $IP"
echo "mi_ip = \"$IP\"" > mi_ip.auto.tfvars
terraform apply
