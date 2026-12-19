terraform {
  required_version = ">= 1.6.0"
  required_providers {
    azurerm = {
      source  = "hashicorp/azurerm"
      version = "= 5.16.0"
    }
  }
}

provider "azurerm" {
  features {}
  subscription_id = var.subscription_id
}

variable "subscription_id" {
  type = string
}

variable "name_suffix" {
  description = "Lowercase letters and digits; choose a globally unique value."
  type        = string
  validation {
    condition     = can(regex("^[a-z][a-z0-9]{5,15}$", var.name_suffix))
    error_message = "Use 6-16 lowercase letters or digits, starting with a letter."
  }
}

variable "container_image" {
  description = "Public container image built from ../app."
  type        = string
}

variable "demo_api_key" {
  description = "Temporary key for the public demo endpoint; never commit its value."
  type        = string
  sensitive   = true
  validation {
    condition     = length(var.demo_api_key) >= 24
    error_message = "Use at least 24 characters."
  }
}

variable "location" {
  type    = string
  default = "Japan East"
}

resource "azurerm_resource_group" "demo" {
  name     = "rg-tf-plan-${var.name_suffix}"
  location = var.location
}

resource "azurerm_servicebus_namespace" "demo" {
  name                = "sb-tf-plan-${var.name_suffix}"
  location            = azurerm_resource_group.demo.location
  resource_group_name = azurerm_resource_group.demo.name
  sku                 = "Basic"
  local_auth_enabled  = true
}

resource "azurerm_servicebus_queue" "orders" {
  name         = "orders"
  namespace_id = azurerm_servicebus_namespace.demo.id
}

resource "azurerm_servicebus_queue_authorization_rule" "publisher" {
  name     = "web-publisher"
  queue_id = azurerm_servicebus_queue.orders.id
  send     = true
  listen   = false
  manage   = false
}

resource "azurerm_container_app_environment" "demo" {
  name                = "cae-tf-plan-${var.name_suffix}"
  location            = azurerm_resource_group.demo.location
  resource_group_name = azurerm_resource_group.demo.name
  # logs_destination omitted: stream only, no Log Analytics workspace.
}

resource "azurerm_container_app" "web" {
  name                         = "ca-tf-plan-${var.name_suffix}"
  container_app_environment_id = azurerm_container_app_environment.demo.id
  resource_group_name          = azurerm_resource_group.demo.name
  revision_mode                = "Single"

  secret {
    name  = "servicebus-connection"
    value = azurerm_servicebus_queue_authorization_rule.publisher.primary_connection_string
  }
  secret {
    name  = "demo-api-key"
    value = var.demo_api_key
  }

  template {
    min_replicas = 0
    max_replicas = 1
    container {
      name   = "web"
      image  = var.container_image
      cpu    = 0.25
      memory = "0.5Gi"
      env {
        name        = "SERVICEBUS_CONNECTION_STRING"
        secret_name = "servicebus-connection"
      }
      env {
        name  = "SERVICEBUS_QUEUE"
        value = azurerm_servicebus_queue.orders.name
      }
      env {
        name        = "DEMO_API_KEY"
        secret_name = "demo-api-key"
      }
    }
  }

  ingress {
    external_enabled = true
    target_port      = 8080
    transport        = "http"
    traffic_weight {
      latest_revision = true
      percentage      = 100
    }
  }
}

output "web_url" {
  value = "https://${azurerm_container_app.web.latest_revision_fqdn}"
}

output "queue_rule_id" {
  value = azurerm_servicebus_queue_authorization_rule.publisher.id
}

output "container_app_id" {
  value = azurerm_container_app.web.id
}
