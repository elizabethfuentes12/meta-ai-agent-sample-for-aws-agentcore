# AGENTS.md — ray-ban-voice-agent-bedrock

Voice agent for Meta Ray-Ban glasses: SwiftUI iOS app + AWS CDK backend (API Gateway, Lambda, Cognito, AgentCore Runtime + Memory) running a Strands agent.

## Layout
- `backend/agent_files/chat_agent.py`: Strands agent. Tools: `web_search` (AgentCore Web Search), `search_imdb`; optional `save_to_obsidian` (needs `OBSIDIAN_BUCKET`), `search_github_repos`/`search_github_code` (need GitHub PAT in SSM).
- `backend/lambdas/`: chat Lambda (Python 3.13, ARM64, 30-day logs). It binds each runtime session to the Cognito `sub`; the client's `session_id` is only hashed into the ID.
- `backend/api_gateway/`: Regional REST API, Cognito authorizer on `POST /chat`, stage throttling. No CORS, no API key.
- `backend/cognito/`: user pool with self sign-up off (create users with `admin-create-user`).
- `backend/agentcore/`: runtime construct (`PYTHON_3_13` zip, no Docker) and execution role (least privilege, includes `bedrock-agentcore:InvokeWebSearch` on `tool/web-search.v1`).
- `backend/meta_agentcore_chat/`: CDK stack. `backend/memory/`: AgentCore Memory.
- `backend/tests/unit/`: pytest (agent tools, stack template assertions).
- `update_ios_config.py`: stores optional secrets in SSM (prompted, or `META_CHAT_*` env vars), deploys, writes `ios/.../AppConfig.swift`.
- `test_api.ipynb`: manual end-to-end checks against a deployed stack.

## Commands
- Install: `cd backend && python3 -m venv .venv && source .venv/bin/activate && pip install -r requirements-dev.txt`
- Test: `cd backend && python -m pytest tests -q`
- Synth: `cd backend && cdk synth` (needs `uv` for the agent zip). Deploy: `python update_ios_config.py -c ...` from this folder.

## Conventions
- Default model `global.anthropic.claude-haiku-5-5` (CDK context `model_id`). Anthropic/OpenAI keys in SSM override it.
- No tool may send data to arbitrary URLs: `http_request` and `browser` were removed. Keep outbound tools bound to fixed hosts (GitHub API, AgentCore, one S3 bucket).
- Tavily was removed; do not reintroduce API-key web search. No secrets, account IDs or profile names in tracked files.
- Never pass API keys as CLI args (shell history). Keep `update_ios_config.py` on prompts or env vars.
- Do not commit `backend/cdk.out`, `backend/agent_files/deployment_package*` (build output).

## State
PR #1 merged: Haiku 5.5, AgentCore Web Search instead of Tavily, http_request dropped, Obsidian off by default.
Edge hardening is in place: runtime session bound to the Cognito `sub`, Regional API, no CORS or API key, self sign-up off, no DynamoDB table, Lambda ARM64/3.13. The iOS "Create Account" screen still calls self sign-up, so sign-up fails until the owner decides how to handle it.
