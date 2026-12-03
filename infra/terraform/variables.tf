variable "project" {
  description = "Name prefix for all resources"
  type        = string
  default     = "cloudops-orderflow"
}

variable "owner" {
  type    = string
  default = "jason"
}

variable "region" {
  description = "Must match the Region your AWS project is pinned to"
  type        = string
  default     = "ap-southeast-2"
}

variable "alert_email" {
  description = "Email for CloudWatch alarms, order notifications and budget alerts"
  type        = string
}

variable "monthly_budget_usd" {
  type    = string
  default = "5"
}

variable "vpc_cidr" {
  type    = string
  default = "10.20.0.0/16"
}

variable "instance_type" {
  type    = string
  default = "t3.micro"
}
