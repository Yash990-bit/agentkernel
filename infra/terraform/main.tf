terraform {
  required_version = ">= 1.6.0"
}

resource "null_resource" "x2_vpc_placeholder" {
  triggers = {
    environment = var.environment
    region      = var.region
  }
}
