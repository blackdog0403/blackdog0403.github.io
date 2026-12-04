#!/usr/bin/env bash
# Destroy the whole stack
# Does: cleans up inside the clusters, then destroys the Terraform stack.
#
# Steps and expected results:
#   1. ./cleanup.sh
#      expect: exit 0; otherwise this script stops before Terraform
#   2. terraform destroy (asks for confirmation; extra arguments go to Terraform)
#   3. remove ./.kubeconfig
#
# Evidence: none (console only)
# Knobs: none (arguments are passed to terraform destroy)
set -Eeuo pipefail
cd "$(dirname "$0")"
./cleanup.sh
terraform destroy "$@"
rm -f .kubeconfig
