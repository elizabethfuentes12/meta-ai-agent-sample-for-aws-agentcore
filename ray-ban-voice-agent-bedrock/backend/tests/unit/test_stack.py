import json
import zipfile

import aws_cdk as cdk
import pytest
from aws_cdk.assertions import Match, Template

import agentcore.agentcore_deployment as deployment
from memory.agentcore_memory import FACTS_NAMESPACE, PREFERENCES_NAMESPACE

# Statements whose actions don't support resource-level permissions.
RESOURCE_STAR_SIDS = {"XRayWrite", "RuntimeMetrics"}


@pytest.fixture(scope="module")
def synth(tmp_path_factory):
    zip_path = tmp_path_factory.mktemp("pkg") / "deployment_package.zip"
    with zipfile.ZipFile(zip_path, "w") as zf:
        zf.writestr("chat_agent.py", "")
    patch = pytest.MonkeyPatch()
    patch.setattr(deployment, "ensure_deployment_package", lambda: str(zip_path))
    from meta_agentcore_chat.meta_agentcore_chat_stack import MetaAgentcoreChatStack

    def _synth(context=None):
        app = cdk.App(context=context or {})
        stack = MetaAgentcoreChatStack(app, "TestStack", env=cdk.Environment(region="us-east-1"))
        return Template.from_stack(stack)

    yield _synth
    patch.undo()


@pytest.fixture(scope="module")
def template(synth):
    return synth()


def _agentcore_role_ids(template):
    return {
        logical_id for logical_id, role in template.find_resources("AWS::IAM::Role").items()
        if "bedrock-agentcore.amazonaws.com" in json.dumps(role["Properties"]["AssumeRolePolicyDocument"])
    }


def _statements(template):
    """Statements of the policies attached to the AgentCore Runtime and Memory roles."""
    role_ids = _agentcore_role_ids(template)
    for res in template.find_resources("AWS::IAM::Policy").values():
        if {r.get("Ref") for r in res["Properties"]["Roles"]} & role_ids:
            yield from res["Properties"]["PolicyDocument"]["Statement"]


def _as_list(value):
    return value if isinstance(value, list) else [value]


def test_runtime_uses_python_3_13(template):
    template.has_resource_properties("AWS::BedrockAgentCore::Runtime", {
        "AgentRuntimeArtifact": {"CodeConfiguration": Match.object_like({"Runtime": "PYTHON_3_13"})},
    })


def test_no_service_wide_actions(template):
    for statement in _statements(template):
        for action in _as_list(statement["Action"]):
            assert action != "*" and not action.endswith(":*"), statement


def test_resource_star_only_where_unavoidable(template):
    for statement in _statements(template):
        if "*" in _as_list(statement["Resource"]):
            assert statement.get("Sid") in RESOURCE_STAR_SIDS, statement


def test_agentcore_roles_have_no_managed_policies(template):
    roles = template.find_resources("AWS::IAM::Role")
    role_ids = _agentcore_role_ids(template)
    assert len(role_ids) == 2
    for logical_id in role_ids:
        assert "ManagedPolicyArns" not in roles[logical_id]["Properties"]


def test_runtime_can_call_web_search(template):
    web_search = [s for s in _statements(template) if s.get("Sid") == "WebSearch"]
    assert len(web_search) == 1
    assert web_search[0]["Action"] == "bedrock-agentcore:InvokeWebSearch"
    assert "tool/web-search.v1" in json.dumps(web_search[0]["Resource"])


def test_default_model_is_current_haiku(template):
    rendered = json.dumps(template.to_json())
    assert "claude-3-haiku" not in rendered
    assert "global.anthropic.claude-haiku-5-5" in rendered


def test_memory_declares_the_namespaces_the_agent_reads(template):
    template.has_resource_properties("AWS::BedrockAgentCore::Memory", {
        "MemoryStrategies": [
            {"SemanticMemoryStrategy": Match.object_like({"NamespaceTemplates": [FACTS_NAMESPACE]})},
            {"UserPreferenceMemoryStrategy": Match.object_like({"NamespaceTemplates": [PREFERENCES_NAMESPACE]})},
        ],
    })


def _put_object_statements(template):
    return [s for s in _statements(template) if "s3:PutObject" in _as_list(s["Action"])]


def test_obsidian_disabled_by_default(template):
    assert _put_object_statements(template) == []
    template.has_resource_properties("AWS::BedrockAgentCore::Runtime", {
        "EnvironmentVariables": Match.object_like({"OBSIDIAN_BUCKET": ""}),
    })


def test_obsidian_bucket_from_context_gets_put_object(synth):
    statements = _put_object_statements(synth({"obsidian_bucket": "my-notes"}))
    assert len(statements) == 1
    assert "s3:::my-notes/*" in json.dumps(statements[0]["Resource"])


def test_chat_lambda_runs_on_arm64_python_313(template):
    template.has_resource_properties("AWS::Lambda::Function", {
        "Runtime": "python3.13",
        "Architectures": ["arm64"],
        "Handler": "lambda_function.lambda_handler",
    })


def test_agent_invoke_is_scoped_to_the_runtime(template):
    statements = [
        s for res in template.find_resources("AWS::IAM::Policy").values()
        for s in res["Properties"]["PolicyDocument"]["Statement"]
        if "bedrock-agentcore:InvokeAgentRuntime" in _as_list(s["Action"])
    ]
    assert len(statements) == 1
    assert "*" not in _as_list(statements[0]["Resource"])


def test_api_is_regional_without_cors_or_api_key(template):
    template.has_resource_properties("AWS::ApiGateway::RestApi", {
        "EndpointConfiguration": {"Types": ["REGIONAL"]},
    })
    template.resource_count_is("AWS::ApiGateway::ApiKey", 0)
    template.resource_count_is("AWS::ApiGateway::UsagePlan", 0)


def test_cognito_has_no_self_sign_up_and_short_refresh_tokens(template):
    template.has_resource_properties("AWS::Cognito::UserPool", {
        "AdminCreateUserConfig": {"AllowAdminCreateUserOnly": True},
    })
    template.has_resource_properties("AWS::Cognito::UserPoolClient", {"RefreshTokenValidity": 30 * 24 * 60})


def test_no_dynamodb_table_stores_prompts(template):
    template.resource_count_is("AWS::DynamoDB::Table", 0)


def test_chat_logs_expire_after_30_days(template):
    template.has_resource_properties("AWS::Logs::LogGroup", {"RetentionInDays": 30})


def test_s3_bucket_denies_plain_http(template):
    template.has_resource_properties("AWS::S3::BucketPolicy", {
        "PolicyDocument": Match.object_like({
            "Statement": Match.array_with([Match.object_like({"Effect": "Deny"})]),
        }),
    })
