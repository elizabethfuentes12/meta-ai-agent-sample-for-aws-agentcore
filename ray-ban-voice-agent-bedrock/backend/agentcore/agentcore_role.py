from aws_cdk import Aws, aws_iam as iam
from constructs import Construct

WEB_SEARCH_ID = "web-search.v1"


def model_resource_arns(model_id: str) -> list[str]:
    """ARNs needed to invoke a foundation model or a cross-Region inference profile."""
    prefix = model_id.split(".", 1)[0]
    is_profile = prefix in ("global", "us", "eu", "apac", "jp", "au", "ca", "us-gov")
    foundation_model = model_id.split(".", 1)[1] if is_profile else model_id
    # A profile can route to the foundation model in any Region it covers (or none, for global).
    arns = [f"arn:{Aws.PARTITION}:bedrock:*::foundation-model/{foundation_model}"]
    if is_profile:
        arns.append(f"arn:{Aws.PARTITION}:bedrock:{Aws.REGION}:{Aws.ACCOUNT_ID}:inference-profile/{model_id}")
    return arns


def agentcore_principal() -> iam.ServicePrincipal:
    return iam.ServicePrincipal(
        "bedrock-agentcore.amazonaws.com",
        conditions={
            "StringEquals": {"aws:SourceAccount": Aws.ACCOUNT_ID},
            "ArnLike": {"aws:SourceArn": f"arn:{Aws.PARTITION}:bedrock-agentcore:{Aws.REGION}:{Aws.ACCOUNT_ID}:*"},
        },
    )


class AgentcoreExecutionRole(Construct):
    """Least-privilege execution role for a direct-code AgentCore Runtime.

    Follows https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/runtime-permissions.html
    """

    def __init__(self, scope: Construct, construct_id: str, runtime_name: str, model_id: str,
                 memory_arn: str, **kwargs) -> None:
        super().__init__(scope, construct_id, **kwargs)
        partition, region, account = Aws.PARTITION, Aws.REGION, Aws.ACCOUNT_ID
        log_groups = f"arn:{partition}:logs:{region}:{account}:log-group:/aws/bedrock-agentcore/runtimes/"

        self.role = iam.Role(self, "ExecutionRole", assumed_by=agentcore_principal())
        statements = [
            iam.PolicyStatement(
                sid="RuntimeLogGroups",
                actions=["logs:CreateLogGroup", "logs:DescribeLogStreams"],
                resources=[f"{log_groups}*"],
            ),
            iam.PolicyStatement(
                sid="UnifiedSpanDestination",
                actions=["logs:PutResourcePolicy"],
                resources=[f"{log_groups}{runtime_name}*"],
            ),
            iam.PolicyStatement(
                sid="DescribeLogGroups",
                actions=["logs:DescribeLogGroups"],
                resources=[f"arn:{partition}:logs:{region}:{account}:log-group:*"],
            ),
            iam.PolicyStatement(
                sid="RuntimeLogStreams",
                actions=["logs:CreateLogStream", "logs:PutLogEvents"],
                resources=[f"{log_groups}*:log-stream:*"],
            ),
            # X-Ray write APIs don't support resource-level permissions.
            iam.PolicyStatement(
                sid="XRayWrite",
                actions=["xray:PutTraceSegments", "xray:PutTelemetryRecords",
                         "xray:GetSamplingRules", "xray:GetSamplingTargets"],
                resources=["*"],
            ),
            iam.PolicyStatement(
                sid="RuntimeMetrics",
                actions=["cloudwatch:PutMetricData"],
                resources=["*"],
                conditions={"StringEquals": {"cloudwatch:namespace": "bedrock-agentcore"}},
            ),
            iam.PolicyStatement(
                sid="BedrockModelInvocation",
                actions=["bedrock:InvokeModel", "bedrock:InvokeModelWithResponseStream"],
                resources=model_resource_arns(model_id),
            ),
            iam.PolicyStatement(
                sid="MemoryDataPlane",
                actions=[
                    "bedrock-agentcore:CreateEvent",
                    "bedrock-agentcore:GetEvent",
                    "bedrock-agentcore:ListEvents",
                    "bedrock-agentcore:DeleteEvent",
                    "bedrock-agentcore:RetrieveMemoryRecords",
                    "bedrock-agentcore:ListMemoryRecords",
                ],
                resources=[memory_arn],
            ),
            iam.PolicyStatement(
                sid="WebSearch",
                actions=["bedrock-agentcore:InvokeWebSearch"],
                resources=[f"arn:{partition}:bedrock-agentcore:{region}:aws:tool/{WEB_SEARCH_ID}"],
            ),
            iam.PolicyStatement(
                sid="AgentSecrets",
                actions=["ssm:GetParameters"],
                resources=[f"arn:{partition}:ssm:{region}:{account}:parameter/metachat/*"],
            ),
        ]
        for statement in statements:
            self.role.add_to_policy(statement)
