output "ec2_ip_publica" {
  value = aws_instance.app.public_ip
}

output "ssh" {
  value = "ssh -i ${trimsuffix(var.ruta_clave_publica, ".pub")} ubuntu@${aws_instance.app.public_ip}"
}

output "tunel" {
  description = "Deja esta terminal abierta y abre http://127.0.0.1:8081 en tu navegador"
  value       = "ssh -i ${trimsuffix(var.ruta_clave_publica, ".pub")} -N -L 8081:127.0.0.1:8080 ubuntu@${aws_instance.app.public_ip}"
}

output "rds_endpoint" {
  value = aws_db_instance.rds.address
}

output "db_admin_password" {
  value     = random_password.admin.result
  sensitive = true
}

output "db_app_password" {
  value     = random_password.app.result
  sensitive = true
}
