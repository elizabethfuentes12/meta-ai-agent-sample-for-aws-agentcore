# Ray-Ban Meta AI Voice Agent — Amazon Bedrock AgentCore

> ⚠️ **Disclaimer:** The iOS code in this project was built with the assistance of [Kiro](https://kiro.dev), an agentic AI IDE, to bridge a gap in Swift/iOS expertise. This is a demo project — it is not intended for production use.

Hands-free AI assistant for [Meta Ray-Ban smart glasses](https://www.meta.com/smart-glasses/) powered by [Amazon Bedrock AgentCore](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/what-is-bedrock-agentcore.html?trk=87c4c426-cddf-4799-a299-273337552ad8&sc_channel=el) and [Strands Agents](https://strandsagents.com). Say a wake word, ask anything — the agent responds through the glasses speakers.

[![AWS CDK](https://img.shields.io/badge/AWS_CDK-2.241.0-orange.svg?style=flat-square&logo=amazon-aws)](https://aws.amazon.com/cdk/)
[![Swift](https://img.shields.io/badge/Swift-5.9-FA7343.svg?style=flat-square&logo=swift)](https://swift.org)
[![Strands Agents](https://img.shields.io/badge/Strands-Agents-blue.svg?style=flat-square)](https://strandsagents.com)
[![AgentCore](https://img.shields.io/badge/Amazon-Bedrock_AgentCore-orange.svg?style=flat-square&logo=amazon-aws)](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/what-is-bedrock-agentcore.html)

<p align="center">
  <img src="ray-ban-voice-agent-bedrock/backend/imagen/ray-ban-ai-agent-ios-app-icon.jpeg" alt="Ray-Ban AI Agent iOS app icon" width="110"/>
  &nbsp;&nbsp;&nbsp;&nbsp;
  <img src="ray-ban-voice-agent-bedrock/backend/imagen/ray-ban-voice-agent-wake-word-imdb-query.jpeg" alt="Ray-Ban voice agent listening for wake word Hey Penelope and answering an IMDb query hands-free" width="200"/>
  &nbsp;&nbsp;&nbsp;&nbsp;
  <img src="ray-ban-voice-agent-bedrock/backend/imagen/ray-ban-ai-agent-cognito-signin-ios.jpeg" alt="Ray-Ban AI agent iOS sign-in screen powered by Amazon Cognito" width="200"/>
</p>

<p align="center">
  <img src="ray-ban-voice-agent-bedrock/backend/imagen/Hands-Free-AI-Voice-Agent-for-Meta-Ray-Ban-Glasses-Amazon-Bedrock-AgentCore.png" alt="Hands-Free AI Voice Agent for Meta Ray-Ban Glasses — Amazon Bedrock AgentCore architecture diagram" width="800"/>
</p>

---

## What This Does

Voice-controlled AI agent that runs on Meta Ray-Ban glasses. The agent uses wake word detection, processes natural language queries, and speaks responses directly through the glasses speakers — no need to touch the phone.

<p align="center">
  <img src="ray-ban-voice-agent-bedrock/backend/imagen/Ray-Ban-Meta-AI-Voice-Agent.png" alt="Ray-Ban Meta AI Voice Agent — hands-free voice flow: wake word, confirmation, question, agent response" width="700"/>
</p>

The agent has access to web search, IMDb ratings, GitHub repository search, notes (Obsidian), and math. Supports [Amazon Bedrock](https://aws.amazon.com/bedrock/?trk=87c4c426-cddf-4799-a299-273337552ad8&sc_channel=el), [Anthropic](https://www.anthropic.com/), and [OpenAI](https://openai.com/) as model providers. Users authenticate via [Amazon Cognito](https://aws.amazon.com/cognito/?trk=87c4c426-cddf-4799-a299-273337552ad8&sc_channel=el) — the API is fully protected, no API keys stored on the device.

---

## Memory Architecture

The agent uses two layers of memory following STM/LTM principles:

**Short-Term Memory (STM)** — conversation context within a session, powered by [Amazon Bedrock AgentCore Runtime isolated sessions](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/agents-tools-runtime.html?trk=87c4c426-cddf-4799-a299-273337552ad8&sc_channel=el). A new session starts each time the glasses connect; all messages in that connection share context.

**Long-Term Memory (LTM)** — user facts and preferences that persist across all sessions, powered by [AgentCore Memory](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/memory.html?trk=87c4c426-cddf-4799-a299-273337552ad8&sc_channel=el). The agent learns your name, location, and preferences over time without any explicit action from you.

---

## Agent Tools

This app uses [Strands Agents](https://strandsagents.com), which makes it simple to extend the agent with new capabilities — just add a `@tool` function in Python. It comes with 5 tools (3 are optional, enabled by configuration):

> 📓 **Obsidian integration note:** This demo saves ideas directly to an [Obsidian](https://obsidian.md) vault stored in Amazon S3. The vault is synced to the Obsidian desktop/mobile app using the [Remotely Save](https://github.com/remotely-save/remotely-save) community plugin, which supports Amazon S3 as a backend. The agent writes structured Markdown notes to S3 — when you open Obsidian, the new notes appear automatically.

| Tool | What it does |
|------|-------------|
| `web_search` | Web search with [AgentCore Web Search](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/built-in-tools.html) — current events, news, facts, any internet query (IAM only, no API key) |
| `search_imdb` | Movie and TV show ratings, cast, director, plot from IMDb |
| `search_github_repos` | Find GitHub repositories by topic, language, or keyword (enabled when `github_pat` is set) |
| `search_github_code` | Find code examples on GitHub (enabled when `github_pat` is set) |
| `save_to_obsidian` | Save ideas as structured Markdown notes to an S3-backed Obsidian vault (enabled when `obsidian_bucket` is set) |

---

## Security

- **Authentication**: [Amazon Cognito](https://aws.amazon.com/cognito/?trk=87c4c426-cddf-4799-a299-273337552ad8&sc_channel=el) User Pool — self sign-up is off; you create users with `admin-create-user`, and they authenticate with JWT tokens
- **Token storage**: iOS [Keychain](https://developer.apple.com/documentation/security/keychain_services) — never UserDefaults
- **API secrets**: [AWS Systems Manager (SSM) Parameter Store](https://docs.aws.amazon.com/systems-manager/latest/userguide/systems-manager-parameter-store.html?trk=87c4c426-cddf-4799-a299-273337552ad8&sc_channel=el) SecureString — never in CloudFormation or code
- **Session**: RefreshToken valid for 30 days — session persists across app restarts and phone locks
- **API**: `POST /chat` requires a valid Cognito JWT. `GET /` (Meta redirect) and the Universal Link file are open.

---

## Components

| Folder | Description |
|--------|-------------|
| `ray-ban-voice-agent-bedrock/backend/` | [AWS Cloud Development Kit (CDK)](https://aws.amazon.com/cdk/?trk=87c4c426-cddf-4799-a299-273337552ad8&sc_channel=el) stack — [Amazon API Gateway](https://aws.amazon.com/api-gateway/?trk=87c4c426-cddf-4799-a299-273337552ad8&sc_channel=el), [AWS Lambda](https://aws.amazon.com/lambda/?trk=87c4c426-cddf-4799-a299-273337552ad8&sc_channel=el), AgentCore Runtime, Amazon Cognito, Memory |
| `ray-ban-voice-agent-bedrock/ios/` | SwiftUI iOS app — voice commands, wake word, Cognito auth |
| `ray-ban-voice-agent-bedrock/backend/agent_files/` | Strands agent with tools |
| `ray-ban-voice-agent-bedrock/update_ios_config.py` | One-command deploy and iOS config update |

---

## Model Providers

The agent uses **Amazon Bedrock by default**. Setting an Anthropic or OpenAI key in SSM switches the model off Bedrock (priority: Anthropic → OpenAI → Bedrock).

| Provider | How to activate | Default model |
|----------|----------------|---------------|
| **Amazon Bedrock** | Default, no extra config | `global.anthropic.claude-haiku-5-5` — change with `-c model_id=...` |
| **Anthropic** | Enter `META_CHAT_ANTHROPIC_API_KEY` at the deploy prompt | `claude-opus-4-6` |
| **OpenAI** | Enter `META_CHAT_OPENAI_API_KEY` at the deploy prompt | `gpt-4o` |

To switch providers without redeploying:

```bash
source ray-ban-voice-agent-bedrock/backend/.venv/bin/activate

# Prompts for each key (Enter skips). Keys are not passed on the command line.
python ray-ban-voice-agent-bedrock/update_ios_config.py --skip-deploy

# Back to Bedrock: delete the key from AWS SSM Parameter Store console
```

Secrets are stored as [SSM Parameter Store SecureString](https://docs.aws.amazon.com/systems-manager/latest/userguide/systems-manager-parameter-store.html?trk=87c4c426-cddf-4799-a299-273337552ad8&sc_channel=el) — never in CloudFormation or code.

---

## Deploy

The setup requires two deployments:

**First deploy** — without iOS-specific values (get the outputs first):

```bash
cd ray-ban-voice-agent-bedrock/backend
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cd ..

source backend/.venv/bin/activate
python update_ios_config.py   # prompts for optional API keys; Enter skips them (Bedrock)
```

After the first deploy, note the outputs:
- `UniversalLinkDomain` — needed for Meta Developer Center registration (see full guide)

**Second deploy** — after registering on Meta Developer Center, add iOS values:

```bash
python update_ios_config.py \
  -c team_id="YOUR_APPLE_TEAM_ID" \
  -c bundle_id="com.example.YourApp" \
  -c obsidian_bucket="your-s3-bucket"
```

This updates the Lambda with Universal Link config and refreshes `AppConfig.swift` with the Cognito values needed by the iOS app.

Full setup guide: [ray-ban-voice-agent-bedrock/README.md](ray-ban-voice-agent-bedrock/README.md)

---

## Extend with OpenClaw

[OpenClaw](https://github.com/openclaw-dev/openclaw) is one of the most popular open-source AI agents right now — it runs autonomously, connects to the messaging apps you already use (WhatsApp, Telegram, Slack, Signal, Discord), and comes with 56+ built-in skills for web browsing, file management, email, calendar, shell commands, and more.

Since this project runs on **Amazon Bedrock AgentCore**, you can host your own OpenClaw instance on the same infrastructure. Use this AWS sample repo to deploy OpenClaw on AgentCore Runtime — each user gets their own isolated container with persistent workspace storage:

👉 **[sample-host-openclaw-on-amazon-bedrock-agentcore](https://github.com/aws-samples/sample-host-openclaw-on-amazon-bedrock-agentcore)**

This gives your Ray-Ban glasses access to the full OpenClaw skill ecosystem on top of the tools already built into this agent.

---

## References

- [Amazon Bedrock AgentCore](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/what-is-bedrock-agentcore.html?trk=87c4c426-cddf-4799-a299-273337552ad8&sc_channel=el)
- [Strands Agents Framework](https://strandsagents.com)
- [Meta Wearables Developer Center](https://wearables.developer.meta.com/)
- [Meta DAT iOS SDK](https://github.com/facebook/meta-wearables-dat-ios)

---

## ⭐ Did this help you?

If this project helped you build something awesome, please consider starring the repo — it helps others discover it too!

[![Star](https://img.shields.io/github/stars/elizabethfuentes12/ray-ban-ai-agent-bedrock?style=social)](https://github.com/elizabethfuentes12/ray-ban-ai-agent-bedrock)

---

## Contributing

Contributions are welcome! See [CONTRIBUTING](CONTRIBUTING.md) for more information.

---

## Security

If you discover a potential security issue in this project, notify AWS/Amazon Security via the [vulnerability reporting page](http://aws.amazon.com/security/vulnerability-reporting/?trk=87c4c426-cddf-4799-a299-273337552ad8&sc_channel=el). Please do **not** create a public GitHub issue.

---

## License

This library is licensed under the MIT-0 License. See the [LICENSE](LICENSE) file for details.
