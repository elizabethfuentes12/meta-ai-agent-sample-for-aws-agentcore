import hashlib
import json
import os
import uuid
import urllib.parse
from agentcore_service import AgentCoreService

AGENT_ARN = os.environ.get("AGENT_ARN")
TEAM_ID = os.environ.get("TEAM_ID", "")
BUNDLE_ID = os.environ.get("BUNDLE_ID", "")


def lambda_handler(event, context):
    method = event.get("httpMethod", "")
    path = event.get("path", "")

    # Apple App Site Association — required for Universal Links
    if "apple-app-site-association" in path:
        return _response(200, {
            "applinks": {
                "apps": [],
                "details": [{"appID": f"{TEAM_ID}.{BUNDLE_ID}", "paths": ["/*"]}]
            }
        })

    # GET / — Meta AI redirects here after registration, redirect to app via URL scheme
    if method == "GET":
        query = event.get("queryStringParameters") or {}
        params = urllib.parse.urlencode(query)
        redirect_url = f"metachatagent://callback?{params}"
        return {
            "statusCode": 302,
            "headers": {"Location": redirect_url},
            "body": "",
        }

    # POST /chat
    if method != "POST":
        return _response(405, {"error": "Method not allowed"})

    # Get authenticated user from Cognito
    request_context = event.get("requestContext", {})
    authorizer = request_context.get("authorizer", {})
    claims = authorizer.get("claims", {})

    # User ID from Cognito (sub = subject, unique user identifier)
    user_id = claims.get("sub", "unknown-user")

    try:
        body = json.loads(event.get("body", "{}"))
    except (json.JSONDecodeError, TypeError):
        return _response(400, {"error": "Invalid JSON body"})

    prompt = body.get("prompt", "").strip()

    # Validate prompt size (prevent abuse)
    MAX_PROMPT_LENGTH = 4000
    if len(prompt) > MAX_PROMPT_LENGTH:
        return _response(400, {"error": f"Prompt too long. Max {MAX_PROMPT_LENGTH} characters"})

    if not prompt:
        return _response(400, {"error": "prompt required"})

    # The client's session_id is only a conversation label. The runtime session is bound to the
    # authenticated user, so one user can never reach another user's session.
    client_session_id = body.get("session_id") or str(uuid.uuid4())
    label_hash = hashlib.sha256(client_session_id.encode()).hexdigest()[:16]
    session_id = f"ioschat-{user_id}-{label_hash}"

    agentcore = AgentCoreService(AGENT_ARN)
    response_text = agentcore.invoke_agent(user_id, prompt, session_id)

    return _response(200, {"response": response_text})


def _response(status_code, body):
    return {
        "statusCode": status_code,
        "headers": {"Content-Type": "application/json"},
        "body": json.dumps(body),
    }
