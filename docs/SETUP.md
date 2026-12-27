# One-Time Setup — CI/CD for FinBot on AgentCore

Do this **once** before the pipeline can run. It provisions the AWS resources
the pipeline can't create for itself, then wires GitHub.

Each AWS step shows **two ways** to do it — the **Console** (click-through) or
the **AWS CLI** (terminal). Pick either; the result is identical.

## ⚠️ Before you copy-paste anything

The JSON and commands below contain **placeholders you must replace with your
own values** — they will NOT work as-is:

| Placeholder | What it is | How to find yours |
|---|---|---|
| `<ACCOUNT_ID>` | Your 12-digit AWS account id | Console: click your name (top-right) — the number in parentheses. CLI: `aws sts get-caller-identity --query Account --output text` |
| `<REGION>` | The region you picked in step 0 | e.g. `us-east-1` — must be the **same region everywhere** (ECR, policies, GitHub `AWS_REGION` variable) |

Two things learners commonly trip on:

- **Every ARN in every policy** needs both substitutions. If a deploy fails
  with `AccessDenied`, a half-replaced ARN is the first thing to check.
- **IAM ARNs have no region** — `arn:aws:iam::<ACCOUNT_ID>:role/...` has a
  double colon. That's correct; don't insert a region there.

## 0. Pick your region

Choose an AWS region **where Bedrock AgentCore is available** (check the AWS
docs for the current list). Examples in this guide use `us-east-1` — replace
with yours everywhere. You'll store it as the `AWS_REGION` variable in step 5.

## 1. Create the ECR repository

**Console:** ECR → **Create repository** → Private → name it `finbot-agentcore-cicd` →
Create. Leave it empty.

**CLI:**
```bash
aws ecr create-repository --repository-name finbot-agentcore-cicd --region <REGION>
```

## 2. Create the execution role (`finbot-cicd-exec`)

This is the role the running agent assumes.

**Console:**

1. IAM → **Roles** → **Create role** → **AWS service**. In the service search
   box type `agentcore`, then select **Amazon Bedrock Agentcore** (listed under
   "Other services") → **Next**. The wizard sets the trust policy for you (it
   names `bedrock-agentcore.amazonaws.com` as the principal — you can verify
   this on the review page).
2. Attach permissions — create an inline policy (ECR pull + CloudWatch Logs).
   **Replace `<REGION>` and `<ACCOUNT_ID>` first** (see "Before you copy-paste"):
   ```json
   {
     "Version": "2012-10-17",
     "Statement": [
       {
         "Effect": "Allow",
         "Action": ["ecr:GetDownloadUrlForLayer", "ecr:BatchGetImage", "ecr:BatchCheckLayerAvailability"],
         "Resource": "arn:aws:ecr:<REGION>:<ACCOUNT_ID>:repository/finbot-agentcore-cicd"
       },
       { "Effect": "Allow", "Action": "ecr:GetAuthorizationToken", "Resource": "*" },
       {
         "Effect": "Allow",
         "Action": ["logs:CreateLogGroup", "logs:CreateLogStream", "logs:PutLogEvents"],
         "Resource": "arn:aws:logs:<REGION>:<ACCOUNT_ID>:*"
       }
     ]
   }
   ```
3. On the final **Name, review, and create** page (the wizard asks for the name
   last), name it `finbot-cicd-exec` → **Create role**. Then open the role and
   **copy its ARN** (`arn:aws:iam::<ACCOUNT_ID>:role/finbot-cicd-exec`) — you
   need it in step 5.

**CLI:** save this trust policy as `trust.json` and the permissions JSON above
(placeholders replaced) as `exec-permissions.json`, then run the commands:
```json
{
  "Version": "2012-10-17",
  "Statement": [{
    "Effect": "Allow",
    "Principal": { "Service": "bedrock-agentcore.amazonaws.com" },
    "Action": "sts:AssumeRole"
  }]
}
```
```bash
aws iam create-role \
  --role-name finbot-cicd-exec \
  --assume-role-policy-document file://trust.json

aws iam put-role-policy \
  --role-name finbot-cicd-exec \
  --policy-name finbot-cicd-exec-permissions \
  --policy-document file://exec-permissions.json

# Print the ARN for step 5:
aws iam get-role --role-name finbot-cicd-exec --query Role.Arn --output text
```

## 3. Create the CI IAM user

This is the identity GitHub Actions uses.

**Console:**

1. IAM → **Users** → **Create user** → name `finbot-cicd-ci` → leave
   **"Provide user access to the AWS Management Console"** unchecked (this is a
   machine identity — nobody signs in as it) → Next.
2. On **Set permissions**, choose **Attach policies directly** → **Create policy**
   (opens a new tab) → switch the editor to **JSON** → paste the policy below
   (least privilege — push to ECR, deploy runtime, pass the exec role).
   **Replace `<REGION>` and `<ACCOUNT_ID>` first** — including inside the
   `PassExecRole` statement:
   ```json
   {
     "Version": "2012-10-17",
     "Statement": [
       { "Sid": "EcrLogin", "Effect": "Allow", "Action": "ecr:GetAuthorizationToken", "Resource": "*" },
       {
         "Sid": "EcrPushPull", "Effect": "Allow",
         "Action": [
           "ecr:BatchCheckLayerAvailability", "ecr:InitiateLayerUpload",
           "ecr:UploadLayerPart", "ecr:CompleteLayerUpload",
           "ecr:PutImage", "ecr:BatchGetImage", "ecr:GetDownloadUrlForLayer"
         ],
         "Resource": "arn:aws:ecr:<REGION>:<ACCOUNT_ID>:repository/finbot-agentcore-cicd"
       },
       {
         "Sid": "DeployRuntime", "Effect": "Allow",
         "Action": [
           "bedrock-agentcore:CreateAgentRuntime", "bedrock-agentcore:UpdateAgentRuntime",
           "bedrock-agentcore:ListAgentRuntimes", "bedrock-agentcore:GetAgentRuntime",
           "bedrock-agentcore:CreateAgentRuntimeEndpoint", "bedrock-agentcore:UpdateAgentRuntimeEndpoint",
           "bedrock-agentcore:GetAgentRuntimeEndpoint", "bedrock-agentcore:ListAgentRuntimeEndpoints",
           "bedrock-agentcore:CreateWorkloadIdentity", "bedrock-agentcore:UpdateWorkloadIdentity",
           "bedrock-agentcore:GetWorkloadIdentity", "bedrock-agentcore:ListWorkloadIdentities"
         ],
         "Resource": "*"
       },
       {
         "Sid": "PassExecRole", "Effect": "Allow",
         "Action": "iam:PassRole",
         "Resource": "arn:aws:iam::<ACCOUNT_ID>:role/finbot-cicd-exec",
         "Condition": { "StringEquals": { "iam:PassedToService": "bedrock-agentcore.amazonaws.com" } }
       }
     ]
   }
   ```
3. In the new tab: **Next** → name the policy `finbot-cicd-ci-permissions` →
   **Create policy** → close the tab.
4. Back in the user wizard: click the **refresh** icon next to "Create policy",
   search for `finbot-cicd-ci-permissions`, **tick its checkbox** → Next →
   **Create user**. (AWS suggests using groups — fine to skip for a
   single-purpose machine user.)
5. Create the access key GitHub Actions will use:
   1. Open the user → **Security credentials** tab → **Create access key**.
   2. Use case: **"Application running outside AWS"** → Next.
   3. Description tag (optional): `github-actions` → **Create access key**.
   4. **Copy the Access key ID and Secret access key now** (or Download .csv) —
      the secret is shown **only this once**. If you lose it, delete the key
      and create a new one.
   5. These two values go into GitHub **Secrets** (step 4) — never into the
      repo, `.env`, or anywhere else.

**CLI:** save the policy above (placeholders replaced) as `ci-permissions.json`, then:
```bash
aws iam create-user --user-name finbot-cicd-ci

aws iam put-user-policy \
  --user-name finbot-cicd-ci \
  --policy-name finbot-cicd-ci-permissions \
  --policy-document file://ci-permissions.json

# Prints AccessKeyId + SecretAccessKey — copy both for step 4:
aws iam create-access-key --user-name finbot-cicd-ci
```

## 4. Set GitHub Secrets

Repo → **Settings → Secrets and variables → Actions → Secrets → New repository secret**.

> ⚠️ Paste every value **raw — no quotes**, and watch for stray leading/trailing
> spaces or newlines (easy to pick up when copying from the AWS .csv). GitHub
> stores the literal text: quotes would become part of the value and break AWS
> auth with a confusing `InvalidClientTokenId` error. The same applies to the
> Variables in step 5.

| Secret | Value |
|---|---|
| `AWS_ACCESS_KEY_ID` | from step 3 |
| `AWS_SECRET_ACCESS_KEY` | from step 3 |
| `GROQ_API_KEY` | your Groq key |
| `SERPAPI_API_KEY` | your SerpAPI key |

## 5. Set GitHub Variables

Same page → **Variables** tab → **New repository variable**:

| Variable | Value |
|---|---|
| `AWS_REGION` | your region (e.g. `us-east-1`) |
| `ECR_REPOSITORY` | `finbot-agentcore-cicd` |
| `EXECUTION_ROLE_ARN` | the ARN from step 2 |
| `AGENT_RUNTIME_NAME` | `finbot_cicd` |

## Done

Push to `main` (or use the **Run workflow** button) to trigger the pipeline.
