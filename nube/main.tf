# Nodo Ruta en AWS: 1 EC2 (NGINX + app1 + app2 en Docker) + RDS PostgreSQL aparte.
# Todo con valores por defecto y lo más pequeño posible. Acceso: solo SSH (22) desde tu IP;
# la aplicación se ve con un túnel SSH (el puerto 8080 NO se abre a Internet).
terraform {
  required_version = ">= 1.5"
  required_providers {
    aws    = { source = "hashicorp/aws", version = "~> 6.0" }
    random = { source = "hashicorp/random", version = "~> 3.0" }
  }
}

provider "aws" {
  region = var.region
  default_tags {
    tags = { Proyecto = "nodo-ruta" }
  }
}

# --- Red por defecto de la cuenta e imagen de Ubuntu 24.04 ---
data "aws_vpc" "default" {
  default = true
}

data "aws_subnets" "default" {
  filter {
    name   = "vpc-id"
    values = [data.aws_vpc.default.id]
  }
  filter {
    name   = "default-for-az"
    values = ["true"]
  }
}

data "aws_ssm_parameter" "ubuntu" {
  name = "/aws/service/canonical/ubuntu/server/24.04/stable/current/amd64/hvm/ebs-gp3/ami-id"
}

# --- Contraseñas de la base (se guardan en el estado local; no subir terraform.tfstate a ningún repositorio) ---
resource "random_password" "admin" {
  length  = 24
  special = false
}

resource "random_password" "app" {
  length  = 24
  special = false
}

# --- Acceso: SSH solo desde tu IP; RDS solo desde la EC2 ---
resource "aws_security_group" "ec2" {
  name        = "nodo-ruta-ec2"
  description = "Nodo Ruta EC2: SSH solo desde la IP del equipo"
  vpc_id      = data.aws_vpc.default.id
}

resource "aws_vpc_security_group_ingress_rule" "ssh" {
  security_group_id = aws_security_group.ec2.id
  description       = "SSH desde mi IP"
  cidr_ipv4         = "${var.mi_ip}/32"
  from_port         = 22
  to_port           = 22
  ip_protocol       = "tcp"
}

resource "aws_vpc_security_group_egress_rule" "ec2_salida" {
  security_group_id = aws_security_group.ec2.id
  description       = "Salida libre (apt, imagenes de Docker, RDS)"
  cidr_ipv4         = "0.0.0.0/0"
  ip_protocol       = "-1"
}

resource "aws_security_group" "rds" {
  name        = "nodo-ruta-rds"
  description = "Nodo Ruta RDS: PostgreSQL solo desde la EC2"
  vpc_id      = data.aws_vpc.default.id
}

resource "aws_vpc_security_group_ingress_rule" "postgres" {
  security_group_id            = aws_security_group.rds.id
  description                  = "PostgreSQL desde la EC2"
  referenced_security_group_id = aws_security_group.ec2.id
  from_port                    = 5432
  to_port                      = 5432
  ip_protocol                  = "tcp"
}

# --- EC2 ---
resource "aws_key_pair" "clave" {
  key_name   = "nodo-ruta"
  public_key = file(pathexpand(var.ruta_clave_publica))
}

resource "aws_instance" "app" {
  ami                    = data.aws_ssm_parameter.ubuntu.value
  instance_type          = var.tipo_instancia
  key_name               = aws_key_pair.clave.key_name
  vpc_security_group_ids = [aws_security_group.ec2.id]

  # La EC2 necesita salida a Internet al arrancar (instala Docker): que la regla de salida exista antes.
  depends_on = [aws_vpc_security_group_egress_rule.ec2_salida]

  metadata_options {
    http_tokens = "required" # IMDSv2
  }

  root_block_device {
    volume_size = 16 # imágenes de Docker; dentro de lo que cubre la capa gratuita
    volume_type = "gp3"
  }

  # Al arrancar instala Docker y el cliente de PostgreSQL (para respaldos).
  user_data = <<-EOT
    #!/bin/bash
    set -eux
    apt-get update
    DEBIAN_FRONTEND=noninteractive apt-get install -y docker.io docker-compose-v2 postgresql-client
    usermod -aG docker ubuntu
    systemctl enable --now docker
  EOT

  tags = { Name = "nodo-ruta" }
}

# --- RDS PostgreSQL 16, sin acceso público ---
resource "aws_db_subnet_group" "rds" {
  name       = "nodo-ruta"
  subnet_ids = data.aws_subnets.default.ids
}

resource "aws_db_instance" "rds" {
  identifier             = "nodo-ruta"
  engine                 = "postgres"
  engine_version         = "16"
  instance_class         = var.clase_db
  allocated_storage      = 20
  storage_encrypted      = true
  db_name                = "nodo"
  username               = "nodo_admin"
  password               = random_password.admin.result
  db_subnet_group_name   = aws_db_subnet_group.rds.name
  vpc_security_group_ids = [aws_security_group.rds.id]
  publicly_accessible    = false
  multi_az               = false

  backup_retention_period = 1    # el plan gratuito limita las copias automáticas a 1 día
  skip_final_snapshot     = true # proyecto de estudio: al destruir no se conserva copia final
  deletion_protection     = false
  apply_immediately       = true
}
