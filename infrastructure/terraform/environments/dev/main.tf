provider "aws" {
  region = var.region
  default_tags {
    tags = {
      Project     = "datagate"
      Environment = "dev"
      ManagedBy   = "terraform"
    }
  }
}

variable "region" {
  type    = string
  default = "us-east-1"
}
variable "availability_zones" {
  type    = list(string)
  default = ["us-east-1a", "us-east-1b"]
}
variable "bucket_name" {
  type        = string
  description = "Globally unique lowercase S3 bucket name."
}
variable "force_bucket_destroy" {
  type        = bool
  default     = false
  description = "Deletes all current and previous S3 versions when destroying the dev stack."
}
variable "image_tag" {
  type    = string
  default = "bootstrap"
}
variable "deploy_services" {
  type    = bool
  default = false
}
variable "nat_gateway_enabled" {
  type        = bool
  default     = true
  description = "NAT is a material hourly cost; set false for no outbound task access."
}
variable "db_instance_class" {
  type    = string
  default = "db.t4g.micro"
}
variable "db_allocated_storage" {
  type    = number
  default = 20
}
variable "db_engine_version" {
  type    = string
  default = "16.4"
}
variable "api_cpu" {
  type    = number
  default = 256
}
variable "api_memory" {
  type    = number
  default = 512
}
variable "worker_cpu" {
  type    = number
  default = 256
}
variable "worker_memory" {
  type    = number
  default = 512
}

module "networking" {
  source               = "../../modules/networking"
  name                 = "datagate-dev"
  vpc_cidr             = "10.40.0.0/16"
  availability_zones   = var.availability_zones
  public_subnet_cidrs  = ["10.40.0.0/24", "10.40.1.0/24"]
  private_subnet_cidrs = ["10.40.10.0/24", "10.40.11.0/24"]
  nat_gateway_enabled  = var.nat_gateway_enabled
}

resource "aws_security_group" "alb" {
  name        = "datagate-dev-alb"
  description = "Public HTTP ingress to the API load balancer"
  vpc_id      = module.networking.vpc_id
  ingress {
    from_port   = 80
    to_port     = 80
    protocol    = "tcp"
    cidr_blocks = ["0.0.0.0/0"]
  }
  egress {
    from_port   = 0
    to_port     = 0
    protocol    = "-1"
    cidr_blocks = ["0.0.0.0/0"]
  }
}
resource "aws_security_group" "api" {
  name   = "datagate-dev-api"
  vpc_id = module.networking.vpc_id
  ingress {
    from_port       = 8000
    to_port         = 8000
    protocol        = "tcp"
    security_groups = [aws_security_group.alb.id]
  }
  egress {
    from_port   = 0
    to_port     = 0
    protocol    = "-1"
    cidr_blocks = ["0.0.0.0/0"]
  }
}
resource "aws_security_group" "worker" {
  name   = "datagate-dev-worker"
  vpc_id = module.networking.vpc_id
  egress {
    from_port   = 0
    to_port     = 0
    protocol    = "-1"
    cidr_blocks = ["0.0.0.0/0"]
  }
}
resource "aws_security_group" "database" {
  name   = "datagate-dev-database"
  vpc_id = module.networking.vpc_id
  ingress {
    from_port       = 5432
    to_port         = 5432
    protocol        = "tcp"
    security_groups = [aws_security_group.api.id, aws_security_group.worker.id]
  }
}

module "storage" {
  source        = "../../modules/storage"
  name          = "datagate-dev"
  bucket_name   = var.bucket_name
  force_destroy = var.force_bucket_destroy
}
module "database" {
  source             = "../../modules/database"
  name               = "datagate-dev"
  subnet_ids         = module.networking.private_subnet_ids
  security_group_ids = [aws_security_group.database.id]
  instance_class     = var.db_instance_class
  allocated_storage  = var.db_allocated_storage
  engine_version     = var.db_engine_version
  db_name            = "datagate"
  db_username        = "datagate"
}
resource "random_password" "jwt" {
  length  = 48
  special = false
}
resource "aws_secretsmanager_secret" "jwt" {
  name                    = "datagate-dev/jwt-secret"
  recovery_window_in_days = 0
}
resource "aws_secretsmanager_secret_version" "jwt" {
  secret_id     = aws_secretsmanager_secret.jwt.id
  secret_string = random_password.jwt.result
}
module "compute" {
  source                   = "../../modules/compute"
  name                     = "datagate-dev"
  region                   = var.region
  vpc_id                   = module.networking.vpc_id
  public_subnet_ids        = module.networking.public_subnet_ids
  private_subnet_ids       = module.networking.private_subnet_ids
  alb_security_group_id    = aws_security_group.alb.id
  api_security_group_id    = aws_security_group.api.id
  worker_security_group_id = aws_security_group.worker.id
  bucket_arn               = module.storage.bucket_arn
  bucket_name              = module.storage.bucket_name
  database_secret_arn      = module.database.secret_arn
  jwt_secret_arn           = aws_secretsmanager_secret.jwt.arn
  image_tag                = var.image_tag
  deploy_services          = var.deploy_services
  api_cpu                  = var.api_cpu
  api_memory               = var.api_memory
  worker_cpu               = var.worker_cpu
  worker_memory            = var.worker_memory
}
