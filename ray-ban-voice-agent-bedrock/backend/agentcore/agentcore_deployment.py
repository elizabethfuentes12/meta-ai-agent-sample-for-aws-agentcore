from aws_cdk import aws_bedrockagentcore as bedrockagentcore, aws_s3_assets as s3_assets
from constructs import Construct
from .agentcore_role import AgentcoreExecutionRole
import hashlib
import os
import subprocess

BACKEND_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
AGENT_FILES_DIR = os.path.join(BACKEND_DIR, "agent_files")
PACKAGE_SCRIPT = os.path.join(BACKEND_DIR, "create_deployment_package.sh")
ZIP_PATH = os.path.join(AGENT_FILES_DIR, "deployment_package.zip")
# Inside the git-ignored build folder, which the package script wipes on every build.
HASH_PATH = os.path.join(AGENT_FILES_DIR, "deployment_package", ".source_sha256")
# Keep in sync with --python-version in create_deployment_package.sh.
AGENT_PYTHON_RUNTIME = "PYTHON_3_13"


def source_hash() -> str:
    digest = hashlib.sha256()
    names = sorted(n for n in os.listdir(AGENT_FILES_DIR) if n.endswith(".py") or n == "requirements.txt")
    for path in [os.path.join(AGENT_FILES_DIR, n) for n in names] + [PACKAGE_SCRIPT]:
        digest.update(os.path.basename(path).encode())
        with open(path, "rb") as handle:
            digest.update(handle.read())
    return digest.hexdigest()


def ensure_deployment_package() -> str:
    """Return the agent zip, rebuilding it when the agent code or requirements changed."""
    current = source_hash()
    if os.path.exists(ZIP_PATH) and os.path.exists(HASH_PATH):
        with open(HASH_PATH, encoding="utf-8") as handle:
            if handle.read().strip() == current:
                return ZIP_PATH
    result = subprocess.run(["bash", PACKAGE_SCRIPT], cwd=BACKEND_DIR, capture_output=True, text=True)
    if result.returncode != 0 or not os.path.exists(ZIP_PATH):
        raise RuntimeError(f"Failed to create deployment package (is `uv` installed?): {result.stderr[-2000:]}")
    with open(HASH_PATH, "w", encoding="utf-8") as handle:
        handle.write(current)
    return ZIP_PATH


class AgentCoreRuntime(Construct):
    def __init__(self, scope: Construct, construct_id: str, **kwargs) -> None:
        super().__init__(scope, construct_id, **kwargs)

    def create_runtime(self, name, description, s3_bucket, model_id, memory_arn, environment_variables=None):
        if environment_variables is None:
            environment_variables = {}

        execution_role = AgentcoreExecutionRole(
            self, "ExecutionRole", runtime_name=name, model_id=model_id, memory_arn=memory_arn,
        )

        code_asset = s3_assets.Asset(self, "AgentCodeAsset", path=ensure_deployment_package())
        code_asset.grant_read(execution_role.role)

        self.runtime = bedrockagentcore.CfnRuntime(
            self, "Runtime",
            agent_runtime_artifact=bedrockagentcore.CfnRuntime.AgentRuntimeArtifactProperty(
                code_configuration=bedrockagentcore.CfnRuntime.CodeConfigurationProperty(
                    code=bedrockagentcore.CfnRuntime.CodeProperty(
                        s3=bedrockagentcore.CfnRuntime.S3LocationProperty(
                            bucket=code_asset.s3_bucket_name,
                            prefix=code_asset.s3_object_key,
                        )
                    ),
                    entry_point=["chat_agent.py"],
                    runtime=AGENT_PYTHON_RUNTIME,
                )
            ),
            agent_runtime_name=name,
            description=description,
            environment_variables=environment_variables,
            network_configuration=bedrockagentcore.CfnRuntime.NetworkConfigurationProperty(network_mode="PUBLIC"),
            role_arn=execution_role.role.role_arn,
        )
        self.runtime.node.add_dependency(execution_role.role)
        self.runtime.node.add_dependency(code_asset)
        self.execution_role = execution_role
        return self.runtime
