from aws_cdk import (
    aws_bedrockagentcore as bedrockagentcore,
    aws_iam as iam,
)
from constructs import Construct
from agentcore.agentcore_role import agentcore_principal, model_resource_arns

# How many days to retain short-term memory events
MEMORY_EXPIRY_DAYS = 90

# Must match the namespaces the agent retrieves from (agent_files/chat_agent.py).
FACTS_NAMESPACE = "/users/{actorId}/facts/"
PREFERENCES_NAMESPACE = "/users/{actorId}/preferences/"


class AgentCoreMemory(Construct):
    """AgentCore Memory Store for long-term user memory across sessions.

    Stores two namespaces per user:
    - /users/{actorId}/facts/       → semantic facts about the user
    - /users/{actorId}/preferences/ → user preferences and habits
    """

    def __init__(self, scope: Construct, construct_id: str, model_id: str, **kwargs) -> None:
        super().__init__(scope, construct_id, **kwargs)

        # Execution role for the memory store
        memory_role = iam.Role(self, "MemoryRole", assumed_by=agentcore_principal())

        self.memory = bedrockagentcore.CfnMemory(
            self, "Memory",
            name="MetaChatAgentMemory",
            description="Long-term memory for Meta Chat Agent — stores user facts and preferences across sessions",
            event_expiry_duration=MEMORY_EXPIRY_DAYS,
            memory_execution_role_arn=memory_role.role_arn,
            memory_strategies=[
                bedrockagentcore.CfnMemory.MemoryStrategyProperty(
                    semantic_memory_strategy=bedrockagentcore.CfnMemory.SemanticMemoryStrategyProperty(
                        name="UserFacts",
                        namespace_templates=[FACTS_NAMESPACE],
                    )
                ),
                bedrockagentcore.CfnMemory.MemoryStrategyProperty(
                    user_preference_memory_strategy=bedrockagentcore.CfnMemory.UserPreferenceMemoryStrategyProperty(
                        name="UserPreferences",
                        namespace_templates=[PREFERENCES_NAMESPACE],
                    )
                ),
            ],
        )

        # Separate policy so it can reference the memory ARN without a Role -> Memory -> Role cycle.
        iam.Policy(
            self, "MemoryRolePolicy",
            roles=[memory_role],
            statements=[
                iam.PolicyStatement(
                    sid="ExtractionModel",
                    actions=["bedrock:InvokeModel", "bedrock:InvokeModelWithResponseStream"],
                    resources=model_resource_arns(model_id),
                ),
                iam.PolicyStatement(
                    sid="MemoryDataPlane",
                    actions=[
                        "bedrock-agentcore:GetEvent",
                        "bedrock-agentcore:ListEvents",
                        "bedrock-agentcore:RetrieveMemoryRecords",
                        "bedrock-agentcore:ListMemoryRecords",
                    ],
                    resources=[self.memory.attr_memory_arn],
                ),
            ],
        )
