terraform {
  required_version = ">= 1.4.0"
  required_providers {
    github = {
      source  = "integrations/github"
      version = "= 6.13.0"
    }
  }
}

provider "github" {
  owner = "fiord-dev"
}

data "github_codespaces_secrets" "lab" {
  full_name = "fiord-dev/terraform-plan-permission-lab"
}

output "secret_names" {
  value = [for secret in data.github_codespaces_secrets.lab.secrets : secret.name]
}
