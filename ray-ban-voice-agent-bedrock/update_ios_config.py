#!/usr/bin/env python3
"""
Post-deploy script for meta-agentcore-chat.

Usage:
    cd meta-agentcore-chat
    python update_ios_config.py -c team_id="YOUR_TEAM_ID" -c bundle_id="com.example.MetaChatAgent"

What it does:
    1. Stores API keys securely in SSM Parameter Store (SecureString)
    2. Runs `cdk deploy --outputs-file outputs.json` in the backend folder
    3. Reads the CDK outputs (ApiUrl, UserPoolId, AppClientId)
    4. Updates ios/MetaChatAgent/Services/AppConfig.swift

SSM keys stored (read from env vars, or typed at a hidden prompt; Enter skips):
    META_CHAT_GITHUB_PAT          → /metachat/github_pat
    META_CHAT_ANTHROPIC_API_KEY   → /metachat/anthropic_api_key (optional, switches the model off Bedrock)
    META_CHAT_OPENAI_API_KEY      → /metachat/openai_api_key (optional, switches the model off Bedrock)
"""

import json
import subprocess
import sys
import os
from getpass import getpass
from pathlib import Path

# Ensure the script runs inside the backend venv
_venv = Path(__file__).parent / "backend" / ".venv"
if not sys.prefix.startswith(str(_venv)):
    print(f"ERROR: Activate the venv first:\n  source backend/.venv/bin/activate\n  python {Path(__file__).name}")
    sys.exit(1)

import boto3

BACKEND_DIR = Path(__file__).parent / "backend"
OUTPUTS_FILE = BACKEND_DIR / "outputs.json"
APP_CONFIG = Path(__file__).parent / "ios/MetaChatAgent/Services/AppConfig.swift"
STACK_NAME = "MetaChatAgentCoreStack"
REGION = os.environ.get("CDK_DEFAULT_REGION") or boto3.session.Session().region_name or "us-west-2"

# Env var (or hidden prompt) → SSM parameter path
SSM_PARAMS = {
    "META_CHAT_GITHUB_PAT":        "/metachat/github_pat",
    "META_CHAT_ANTHROPIC_API_KEY": "/metachat/anthropic_api_key",
    "META_CHAT_OPENAI_API_KEY":    "/metachat/openai_api_key",
}


# Secrets must not reach `cdk deploy` (CLI args and shell history); they come from env vars or the prompt.
SECRET_CONTEXT_KEYS = {"github_pat", "anthropic_api_key", "openai_api_key"}


def run(cmd, cwd=None, check=True):
    print(f"  $ {' '.join(cmd)}")
    result = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True)
    if check and result.returncode != 0:
        print(f"  ERROR: {result.stderr.strip()}")
        sys.exit(1)
    return result.stdout.strip()


def store_ssm_secrets():
    """Store secrets in SSM SecureString. Keys never go on the command line."""
    print("\n[0/4] Storing secrets in SSM Parameter Store (SecureString)...")
    ssm = boto3.client("ssm", region_name=REGION)
    for env_name, path in SSM_PARAMS.items():
        value = os.environ.get(env_name) or (getpass(f"  {env_name} (Enter to skip): ") if sys.stdin.isatty() else "")
        if value:
            ssm.put_parameter(Name=path, Value=value, Type="SecureString", Overwrite=True)
            print(f"  ✅ {path}")


def deploy(extra_args):
    print("\n[1/4] Deploying CDK stack...")
    venv_bin = BACKEND_DIR / ".venv" / "bin"
    # CDK is a global npm tool; activate venv so `python app.py` uses the right packages
    activate = f"source {venv_bin}/activate"
    cdk_cmd = " ".join([
        "cdk", "deploy",
        f"--outputs-file {OUTPUTS_FILE}",
    ] + extra_args)
    result = subprocess.run(
        f"{activate} && {cdk_cmd}",
        shell=True,
        cwd=BACKEND_DIR,
        executable="/bin/bash",
    )
    if result.returncode != 0:
        print("  ERROR: CDK deploy failed.")
        sys.exit(1)


def read_outputs():
    print("\n[2/4] Reading CDK outputs...")
    if not OUTPUTS_FILE.exists():
        print("  ERROR: outputs.json not found. Deploy failed?")
        sys.exit(1)

    with open(OUTPUTS_FILE) as f:
        data = json.load(f)

    stack_outputs = data.get(STACK_NAME, {})
    if not stack_outputs:
        print(f"  ERROR: No outputs found for stack '{STACK_NAME}'")
        print(f"  Available stacks: {list(data.keys())}")
        sys.exit(1)

    api_url = stack_outputs.get("ApiUrl", "").rstrip("/")
    user_pool_id = stack_outputs.get("UserPoolId", "")
    app_client_id = stack_outputs.get("AppClientId", "")

    print(f"  ApiUrl:      {api_url}")
    print(f"  UserPoolId:  {user_pool_id}")
    print(f"  AppClientId: {app_client_id}")

    return api_url, user_pool_id, app_client_id


def update_app_config(api_url, user_pool_id, app_client_id):
    print("\n[3/4] Updating AppConfig.swift...")

    content = f"""import Foundation

enum AppConfig {{
    static let apiBaseURL = "{api_url}"
    static let userPoolId = "{user_pool_id}"
    static let appClientId = "{app_client_id}"
    static let awsRegion = "{REGION}"

    static var chatURL: URL {{ URL(string: "\\(apiBaseURL)/chat")! }}
}}
"""
    APP_CONFIG.write_text(content)
    print(f"  Updated: {APP_CONFIG}")


def print_summary(api_url, user_pool_id, app_client_id):
    print("\n" + "="*60)
    print("  Deploy complete!")
    print("="*60)
    print(f"  API URL:      {api_url}")
    print(f"  UserPoolId:   {user_pool_id}")
    print(f"  AppClientId:  {app_client_id}")
    print()
    print("  Secrets are in SSM (encrypted) when you entered them:")
    for path in SSM_PARAMS.values():
        print(f"    {path}")
    print("="*60 + "\n")


def main():
    extra_args = sys.argv[1:]

    skip_deploy = "--skip-deploy" in extra_args
    extra_args = [a for a in extra_args if a != "--skip-deploy"]

    secret_args = [a for a in extra_args if a.partition("=")[0] in SECRET_CONTEXT_KEYS]
    if secret_args:
        keys = ", ".join(sorted({a.partition("=")[0] for a in secret_args}))
        print(f"ERROR: {keys} must not be passed with -c. Export META_CHAT_* env vars or enter them at the prompt.")
        sys.exit(1)

    # Always sync secrets to SSM (even on --skip-deploy)
    store_ssm_secrets()

    if not skip_deploy:
        deploy(extra_args)

    api_url, user_pool_id, app_client_id = read_outputs()
    update_app_config(api_url, user_pool_id, app_client_id)
    print_summary(api_url, user_pool_id, app_client_id)


if __name__ == "__main__":
    main()
