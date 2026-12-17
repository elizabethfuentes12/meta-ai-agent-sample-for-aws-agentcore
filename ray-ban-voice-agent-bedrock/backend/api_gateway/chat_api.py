from aws_cdk import (
    aws_apigateway as apigw,
    aws_lambda,
    aws_cognito as cognito,
)
from constructs import Construct


class ChatAPI(Construct):
    """API Gateway with Cognito authorization for chat endpoints"""

    def __init__(
        self,
        scope: Construct,
        construct_id: str,
        user_pool: cognito.UserPool,
        chat_handler: aws_lambda.Function,
        **kwargs
    ) -> None:
        super().__init__(scope, construct_id, **kwargs)

        self.api = apigw.RestApi(
            self, "ChatApi",
            rest_api_name="MetaChatAgentCore",
            description="API for iOS Chat + AgentCore with Cognito auth",
            endpoint_configuration=apigw.EndpointConfiguration(types=[apigw.EndpointType.REGIONAL]),
            deploy_options=apigw.StageOptions(
                stage_name="prod",
                throttling_rate_limit=50,
                throttling_burst_limit=100,
            ),
        )

        # Cognito Authorizer
        self.authorizer = apigw.CognitoUserPoolsAuthorizer(
            self, "CognitoAuthorizer",
            cognito_user_pools=[user_pool],
            authorizer_name="CognitoAuth",
        )

        integration = apigw.LambdaIntegration(chat_handler, proxy=True)

        # POST /chat - protected with Cognito JWT token
        chat_resource = self.api.root.add_resource("chat")
        chat_resource.add_method(
            "POST",
            integration,
            authorizer=self.authorizer,
            authorization_type=apigw.AuthorizationType.COGNITO,
        )

        # GET / endpoint - Meta AI redirect (NO AUTH)
        self.api.root.add_method("GET", integration)

        # GET /.well-known/apple-app-site-association - Universal Links (NO AUTH)
        well_known = self.api.root.add_resource(".well-known")
        well_known.add_resource("apple-app-site-association").add_method("GET", integration)
