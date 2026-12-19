# Sardi Sathi on AWS - Step-by-Step Guide

This guide explains how to deploy Sardi Sathi on AWS from scratch.
It does not run any AWS command for you. You do each step in the AWS Console.

Important: AWS services cost money. You have about 100 USD in credits.
Follow the "Keep costs low" tips in each step.

## 1. Pick one region and stay in it

Use one region for everything. Recommended: `ap-southeast-2` (Oregon).
Many Bedrock models are available there, and Strands defaults to it.

In the AWS Console top-right, select `ap-southeast-2` and keep it.

## 2. Create a budget alert (do this first)

1. Open AWS Billing and Cost Management.
2. Go to Budgets -> Create budget.
3. Choose "Cost budget", monthly, amount 20 USD (or your limit).
4. Add an email alert at 50%, 80%, and 100%.
5. This protects your 100 USD credits.

## 3. Create an IAM user for the app (not root)

1. Open IAM -> Users -> Create user. Name: `sardi-sathi-app`.
2. Attach policies later (least privilege). For now attach `AmazonBedrockFullAccess` only if you want the app to call Bedrock.
3. Create access keys for local testing only. Store them in your local `.env` or AWS CLI profile, never in the project.
4. Never commit keys. `.gitignore` already ignores `.env`.

Better for production: use an IAM role on Lambda instead of access keys.

## 4. Enable Bedrock model access

1. Open Amazon Bedrock -> Model access.
2. Request access to the model you will use (for example Amazon Nova Micro or an Anthropic Claude model).
3. Wait until status shows "Access granted".
4. Cost: you pay per 1,000 tokens. Start with a small/cheap model.

Set in your Lambda environment or local `.env`:
- `BEDROCK_ENABLED=true`
- `AWS_REGION=ap-southeast-2`
- `BEDROCK_MODEL_ID=` (leave empty for Strands default, or set a model id)

## 5. Deploy the backend (FastAPI) to Lambda

Option A (simplest for a hackathon): AWS Lambda Web Adapter
- Package the `backend/` folder with dependencies.
- Use `backend/lambda_handler.py` as the handler (`lambda_handler.handler`).
- Need the `mangum` package installed in the package.

Option B: Container image
- Build a Docker image with the FastAPI app.
- Push to Amazon ECR.
- Create a Lambda function from the container image.

Then add an API Gateway (HTTP API) in front of Lambda:
- Create HTTP API -> Integration: Lambda function.
- Route: `ANY /{proxy+}` to Lambda.
- Enable CORS for your Amplify domain.
- Note the Invoke URL. This becomes your API base URL.

## 6. Deploy the frontend to AWS Amplify

1. Push your repo to GitHub (or connect Amplify to your Git provider).
2. Open AWS Amplify -> New app -> Host web app.
3. Connect the repository. Build settings: Amplify can serve `frontend/` as static files.
   - If needed, set the app root to `frontend`.
4. After deploy, Amplify gives a public URL like `https://main.xxxxx.amplifyapp.com`.

Connect frontend to backend:
- Edit `frontend/index.html` or set before `app.js`:
  `window.SARDI_API_BASE = "https://your-api-gateway-url";`
- Or inject it at build time.

## 7. (Later) Add DynamoDB for profiles and community reports

Phase 5 of the app will add:
- Table `sardi-profiles` (partition key: user or device id).
- Table `sardi-community-reports` (partition key: location group, sort key: timestamp).
Keep on-demand capacity to stay cheap. Do not store names or health details.

## 8. (Later) Add Amazon Cognito for sign-in

- Create a User Pool.
- Frontend uses Amplify Auth or Cognito hosted UI.
- Backend verifies JWT tokens on protected routes.
Only add this if you need accounts. The MVP works without sign-in.

## 9. Monitoring and logs

- CloudWatch Logs are created automatically for Lambda.
- Set log retention to 7 days to save money.
- Add a CloudWatch alarm on Lambda errors and high cost.

## 10. Keep costs low checklist

- Use one region.
- Use small/cheap Bedrock models and low token limits.
- Keep Lambda memory at 512 MB or less.
- Set API Gateway throttling (for example 10 requests/second).
- Turn off unused resources when done (delete stacks).
- Keep DynamoDB on-demand and low traffic.
- Delete the Amplify app and Lambda when the hackathon ends to stop charges.

## Security checklist

- Never commit `.env` or AWS keys.
- Use IAM roles for Lambda, not long-lived keys.
- Restrict CORS to your Amplify domain in production (not `*`).
- Validate all inputs (already done in Pydantic models).
- Community reports are always labeled as community reports, never official data.
- The app never diagnoses or prescribes. Keep that rule in the AI system prompt.

## Local vs AWS

Local (now): `http://127.0.0.1:8000` serves frontend + API.
AWS (later): Amplify URL for frontend, API Gateway URL for backend.
Set `window.SARDI_API_BASE` to switch.