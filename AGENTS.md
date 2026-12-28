# AGENTS.md

Hands-free voice agent for Meta Ray-Ban glasses. The only project is `ray-ban-voice-agent-bedrock/`: a SwiftUI iOS app (`ios/`) and an AWS CDK v2 backend (`backend/`) that runs a Strands agent on AgentCore Runtime. The nested `ray-ban-voice-agent-bedrock/AGENTS.md` holds the project details; this file holds what applies to the whole repo. Stack: Python 3.13, aws-cdk-lib 2.279.0, strands-agents 1.69.0, bedrock-agentcore 1.30.0, boto3 1.45.0.

Paths below start at the repo root.

## Commands

```bash
# Setup: the venv must be at ray-ban-voice-agent-bedrock/backend/.venv (the deploy script checks for it)
cd ray-ban-voice-agent-bedrock/backend
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt

# Unit tests: offline, no AWS calls; must pass before a change is done
cd ray-ban-voice-agent-bedrock/backend && python -m pytest tests -q

# Synth needs the cdk CLI (npm install -g aws-cdk, not in requirements) and uv
cd ray-ban-voice-agent-bedrock/backend && cdk synth

# Rebuild the agent zip by hand (synth also rebuilds it when the agent code or requirements change)
cd ray-ban-voice-agent-bedrock/backend && ./create_deployment_package.sh

# Deploy: calls AWS, needs approval. Run from ray-ban-voice-agent-bedrock/ with the venv active
python update_ios_config.py -c anthropic_api_key="sk-ant-..."   # add --skip-deploy to sync SSM secrets only
```

## Gotchas

- Model ids live in code, not in the README. The Bedrock default is `global.anthropic.claude-haiku-5-5` (`ray-ban-voice-agent-bedrock/backend/meta_agentcore_chat/meta_agentcore_chat_stack.py:26`, `ray-ban-voice-agent-bedrock/backend/agent_files/chat_agent.py:37`). The root README's provider table still says `claude-3-haiku`; treat it as stale.
- The region is set in two places that disagree. `backend/app.py:7` falls back to `us-west-2`, while `update_ios_config.py` writes SSM secrets to `us-east-1` (`REGION`). Export `AWS_DEFAULT_REGION` (or `CDK_DEFAULT_REGION`) before deploying so both use the same region.
- The agent ships as a zip built for ARM64 with `uv pip --python-platform aarch64-manylinux2014 --python-version 3.13`. The Python version must match `AGENT_PYTHON_RUNTIME` in `backend/agentcore/agentcore_deployment.py:15`.
- `backend/agent_files/requirements.txt` is what gets zipped into the agent runtime, so a pin change there changes the deployed agent. `backend/requirements.txt` only holds CDK-side pins.
- Generated, git-ignored files: `backend/outputs.json` (written by `cdk deploy`) and `ios/MetaChatAgent/Services/AppConfig.swift` (written by `update_ios_config.py`). Change the script, not the generated file.
- Secrets go to SSM Parameter Store as SecureString (`/metachat/*`), never into CDK context files, code or CloudFormation.

## Conventions

- No Docker. Lambda and AgentCore code ships as zip assets. Do not add `DockerImageFunction`, bundling images or local containers.
- Keep outbound tools bound to fixed hosts (GitHub API, AgentCore, one S3 bucket). `http_request` and `browser` tools were removed on purpose; do not re-add them.
- Tests stub the agent zip (`ensure_deployment_package` is monkeypatched), so `pytest` needs no `uv` and no AWS credentials.

## Boundaries

- Always: run `python -m pytest tests -q` from `ray-ban-voice-agent-bedrock/backend` before finishing. Keep the zip build and `AGENT_PYTHON_RUNTIME` in sync.
- Ask first: adding or changing a pin in either requirements file; changing the default model id or the deploy region; adding a tool that makes outbound network calls; running `cdk deploy` or `update_ios_config.py` without the user's approval.
- Never: commit `.env`, `outputs.json`, `cdk.out`, `deployment_package*`, or a generated `AppConfig.swift` with real values; put account IDs, ARNs, profile names or API keys in tracked files; hand-edit a generated file.
