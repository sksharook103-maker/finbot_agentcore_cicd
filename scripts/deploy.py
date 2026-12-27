"""Create or update the FinBot AgentCore runtime with a freshly-built image.

Run by the CD job after the image is pushed to ECR. All config comes from
environment variables (set by the workflow from repo Secrets + Variables):

  AWS_REGION           e.g. eu-north-1
  AGENT_RUNTIME_NAME   e.g. finbot_cicd
  IMAGE_URI            full ECR image URI incl. tag
  EXECUTION_ROLE_ARN   arn of finbot-cicd-exec
  GROQ_API_KEY         passed through to the runtime as an env var
  SERPAPI_API_KEY      passed through to the runtime as an env var
"""
import os
import sys

import boto3


def env(name: str) -> str:
    value = os.environ.get(name)
    if not value:
        sys.exit(f"Missing required environment variable: {name}")
    return value


def find_runtime_id(client, name: str):
    """Return the runtime id for `name`, or None if it does not exist yet."""
    kwargs = {}
    while True:
        resp = client.list_agent_runtimes(**kwargs)
        for rt in resp.get("agentRuntimes", []):
            if rt.get("agentRuntimeName") == name:
                return rt.get("agentRuntimeId")
        token = resp.get("nextToken")
        if not token:
            return None
        kwargs = {"nextToken": token}


def main() -> None:
    region = env("AWS_REGION")
    runtime_name = env("AGENT_RUNTIME_NAME")
    image_uri = env("IMAGE_URI")
    role_arn = env("EXECUTION_ROLE_ARN")
    app_env = {
        "GROQ_API_KEY": env("GROQ_API_KEY"),
        "SERPAPI_API_KEY": env("SERPAPI_API_KEY"),
    }

    client = boto3.client("bedrock-agentcore-control", region_name=region)
    artifact = {"containerConfiguration": {"containerUri": image_uri}}
    network = {"networkMode": "PUBLIC"}

    existing_id = find_runtime_id(client, runtime_name)
    if existing_id:
        print(f"Updating existing runtime '{runtime_name}' ({existing_id})")
        client.update_agent_runtime(
            agentRuntimeId=existing_id,
            agentRuntimeArtifact=artifact,
            roleArn=role_arn,
            networkConfiguration=network,
            environmentVariables=app_env,
        )
    else:
        print(f"Creating new runtime '{runtime_name}'")
        client.create_agent_runtime(
            agentRuntimeName=runtime_name,
            agentRuntimeArtifact=artifact,
            roleArn=role_arn,
            networkConfiguration=network,
            environmentVariables=app_env,
        )
    print("Deploy call submitted successfully.")


if __name__ == "__main__":
    main()
