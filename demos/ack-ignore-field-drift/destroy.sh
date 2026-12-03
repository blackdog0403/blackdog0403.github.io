#!/usr/bin/env bash
# Cleans up inside the clusters, then destroys the Terraform stack (Terraform
# asks for confirmation). Extra arguments go to Terraform.
set -Eeuo pipefail
cd "$(dirname "$0")"
./cleanup.sh
terraform destroy "$@"
rm -f .kubeconfig
