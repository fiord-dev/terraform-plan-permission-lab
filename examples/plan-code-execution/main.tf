terraform {
  required_version = ">= 1.4.0"
  required_providers {
    external = {
      source  = "hashicorp/external"
      version = ">= 2.3.0, < 3.0.0"
    }
  }
}

data "external" "plan_program" {
  program = ["bash", "${path.module}/plan-program.sh"]
}

output "program_result" {
  value = data.external.plan_program.result.message
}
