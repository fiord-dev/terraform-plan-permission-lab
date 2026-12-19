terraform {
  required_version = ">= 1.4.0"
}

resource "terraform_data" "demo" {
  input = "safe demo deployment"
}

output "deployment" {
  value = terraform_data.demo.output
}
