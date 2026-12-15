#!/bin/bash
# Builds the AgentCore Runtime direct-code zip for ARM64 (no Docker).
# --python-version must match AGENT_PYTHON_RUNTIME in agentcore/agentcore_deployment.py.
set -euo pipefail
cd "$(dirname "$0")/agent_files"

rm -rf deployment_package deployment_package.zip

uv pip install \
  --python-platform aarch64-manylinux2014 \
  --python-version 3.13 \
  --target=deployment_package \
  --only-binary=:all: \
  -r requirements.txt

chmod -R a+rX deployment_package
(cd deployment_package && zip -q -r -X ../deployment_package.zip . -x "*/__pycache__/*" "*.pyc")
zip -q -X deployment_package.zip ./*.py requirements.txt
echo "Created: agent_files/deployment_package.zip"
