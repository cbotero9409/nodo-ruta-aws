variable "region" {
  description = "Región de AWS"
  type        = string
  default     = "us-east-2"
}

variable "mi_ip" {
  description = "Tu IP pública (solo la dirección, sin /32). La escribe actualizar_ip.sh en mi_ip.auto.tfvars"
  type        = string
  validation {
    condition     = can(regex("^([0-9]{1,3}\\.){3}[0-9]{1,3}$", var.mi_ip))
    error_message = "mi_ip debe ser una dirección IPv4, por ejemplo 203.0.113.10"
  }
}

variable "ruta_clave_publica" {
  description = "Clave PÚBLICA SSH que se instalará en la EC2 (la privada nunca pasa por Terraform)"
  type        = string
  default     = "~/.ssh/nodo-ruta-aws.pub"
}

variable "tipo_instancia" {
  description = "Tipo de la EC2 (el más pequeño elegible a capa gratuita en esta cuenta)"
  type        = string
  default     = "t3.micro"
}

variable "clase_db" {
  description = "Clase de la instancia RDS"
  type        = string
  default     = "db.t3.micro"
}
