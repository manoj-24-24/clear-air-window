# Clear Air Window on AWS - Build and Deploy Guide

This guide takes you from local project to a running AWS deployment.

You use four AWS services:

| Service | Job in Clear Air Window |
|---------|-------------------------|
| **AWS Amplify** | Hosts the frontend files (`frontend/`). Gives you a public HTTPS URL. |
| **AWS Lambda** | Runs the FastAPI backend (`clear-air-window-api`) and the hourly snapshot job (`clear-air-window-snapshot`). |
| **Amazon API Gateway (HTTP API)** | Gives the API a public HTTPS URL and sends requests to the API Lambda. |
| **Amazon DynamoDB** | Stores saved grounds, practice plans and hourly snapshots. One table: `pk` / `sk` keys. |
| **Amazon EventBridge** | Runs the snapshot Lambda every hour. The Lambda saves Open-Meteo weather + air quality snapshots in DynamoDB. |

The local app still works as before. Local storage stays in memory. DynamoDB is
used only when `STORAGE_BACKEND=dynamodb`, which the AWS template sets.

```
Browser
  |
  +--> Amplify URL  (static frontend: frontend/)
  |
  +--> API Gateway URL  --> Lambda clear-air-window-api  --> DynamoDB (grounds, plans, snapshots)
                                                                 ^
EventBridge (rate 1 hour) --> Lambda clear-air-window-snapshot --+
                                  |
                                  +--> Open-Meteo weather + air quality
```

## Step 0 - Before you start

You need:

- An AWS account with your credits.
- AWS CLI installed (`aws --version`).
- AWS SAM CLI installed (`sam --version`). See Step 2.
- Python 3.12 virtual environment in the project (`.venv`).
- Docker is NOT needed.

Pick one region and use it everywhere. This guide uses `ap-southeast-2` (Oregon).
In the AWS Console, select `ap-southeast-2` at the top right and keep it.

> **New AWS Free plan accounts (Sign up for AWS new experience):** each project is locked to one region. For India it is `ap-southeast-2` (Sydney). Calls to other regions fail with an organization policy error. Use the region shown in AWS Settings, or run `AWS_REGION=<region> bash aws/deploy.sh`.


### Add a budget alert first

1. Open **AWS Billing and Cost Management -> Budgets -> Create budget**.
2. Choose **Cost budget**, monthly, amount 10-20 USD.
3. Add an email alert at 50%, 80% and 100%.

This protects your credits.

## Step 1 - Connect the AWS CLI

Run in Git Bash:

```bash
aws configure
```

Enter your Access Key ID, Secret Access Key, region `ap-southeast-2`, output `json`.
Never commit these keys. `.gitignore` already ignores `.env`.

Check it works:

```bash
aws sts get-caller-identity
```

You should see your account ID.

## Step 2 - Install AWS SAM CLI

SAM CLI packages and deploys the Lambda functions, API Gateway, DynamoDB table
and EventBridge rule from one file (`aws/template.yaml`).

On Windows (PowerShell or Git Bash):

```bash
winget install Amazon.SAM-CLI
```

If winget fails, install SAM CLI into the project virtual environment:

```bash
.venv/Scripts/python.exe -m pip install aws-sam-cli
```

`aws/deploy.sh` finds `.venv/Scripts/sam.exe` automatically.

Or download the Windows installer from the AWS SAM CLI install page:
https://docs.aws.amazon.com/serverless-application-model/latest/developerguide/install-sam-cli.html

Close and reopen the terminal, then check:

```bash
sam --version
```

## Step 3 - Build the Lambda package

The API Lambda needs FastAPI, Mangum and other packages built for Linux.
This script copies `backend/` and installs Linux (manylinux) wheels into
`aws/dist/api/`:

```bash
.venv/Scripts/python.exe scripts/build_aws.py
```

You should see: `Build ready: .../aws/dist/api (.. MB)`.

Notes:
- `boto3` is already in the Lambda Python runtime. It is not bundled.
- Re-run this script every time you change backend code.

## Step 4 - Deploy the backend stack

One command builds and deploys everything:

```bash
bash aws/deploy.sh
```

The script runs `sam deploy` for stack `clear-air-window` in `ap-southeast-2`.
The first run asks nothing (defaults are used) and creates a small S3 bucket
for the package (through `--resolve-s3`). The stack creates:

- DynamoDB table (pay-per-request, TTL on)
- HTTP API with CORS
- Lambda `clear-air-window-api` (Mangum + FastAPI)
- Lambda `clear-air-window-snapshot`
- EventBridge schedule `clear-air-window-hourly-snapshot` (`rate(1 hour)`)

Deploy takes about 2-4 minutes. When it finishes, the script prints the API URL,
for example:

```
https://abc123def4.execute-api.ap-southeast-2.amazonaws.com/prod/
```

Write this URL down. It goes into the frontend in Step 7.

If you deploy by hand instead:

```bash
sam deploy --guided --template-file aws/template.yaml --stack-name clear-air-window --region ap-southeast-2
```

Answer: Stack name `clear-air-window`, region `ap-southeast-2`, keep default
parameters, allow IAM role creation `Y`, disable rollbacks `N`, save arguments
to `samconfig.toml` `Y`.

## Step 5 - Check the API

Set your URL in the shell:

```bash
API_URL="https://abc123def4.execute-api.ap-southeast-2.amazonaws.com/prod"
curl "$API_URL/health"
```

Expected: `{"status":"ok","service":"clear-air-window-api",...}`.

Test grounds (DynamoDB-backed):

```bash
curl "$API_URL/api/grounds"
curl -X POST "$API_URL/api/grounds" -H "Content-Type: application/json" \
  -d '{"name":"My Ground","city":"Bengaluru","latitude":12.97,"longitude":77.59}'
```

Save the `id` from the reply, then delete it:

```bash
curl -X DELETE "$API_URL/api/grounds/<id>"
```

Delete must work, then `GET /api/grounds` must not show it.

Test live forecast through Lambda:

```bash
curl "$API_URL/api/forecast?latitude=28.6139&longitude=77.2090&timezone=auto&hours=3"
```

The first call seeds the 5 sample grounds in DynamoDB.

## Step 6 - Check EventBridge and the snapshot Lambda

The EventBridge rule runs every hour. To test it now without waiting, run the
function by hand:

```bash
aws lambda invoke \
  --function-name clear-air-window-snapshot \
  --region ap-southeast-2 \
  --cli-binary-format raw-in-base64-out \
  --payload '{}' snapshot-out.json
cat snapshot-out.json
```

Expected: `{"status":"ok","grounds":...,"snapshots_saved":...,"errors":[]}`.

Check that snapshots reached DynamoDB through the API:

```bash
curl "$API_URL/api/snapshots"
```

Expected: `count` > 0, each snapshot has `aqi`, `temperature_c` and
`best_window_start`.

In the AWS Console:
- **EventBridge -> Rules** (or Schedules): rule `clear-air-window-hourly-snapshot`
  shows the rate and target `clear-air-window-snapshot`.
- **CloudWatch -> Log groups**: `/aws/lambda/clear-air-window-api` and
  `/aws/lambda/clear-air-window-snapshot`.

Tip: set log retention to 7 days for both log groups to keep costs low.

## Step 7 - Point the frontend to the API

Open `frontend/config.js` and put your API URL inside the quotes. Keep the
trailing slash:

```js
window.CLEAR_AIR_API_BASE = "https://abc123def4.execute-api.ap-southeast-2.amazonaws.com/prod/";
```

When this is empty, the frontend calls the same server (`/`), which is what the
local app needs. Do not change it for local runs.

## Step 8 - Deploy the frontend with AWS Amplify

Amplify builds nothing for this app. It only serves the `frontend/` folder
(see `amplify.yml` in the repo root).

### Option A - GitHub (recommended)

1. Put the project on GitHub (create a repo, then push). Do not push `.env`.
2. Open **AWS Amplify -> New app -> Host web app**.
3. Choose **GitHub**, allow access, pick the repo and branch (`main`).
4. Amplify finds `amplify.yml` automatically. Keep the default build settings.
5. Click **Save and deploy**. Wait 2-3 minutes.
6. Amplify gives a URL like `https://main.abc123xyz.amplifyapp.com`.

### Option B - No Git (drag and drop)

1. Open **AWS Amplify -> New app -> Host web app -> Deploy without Git provider**.
2. Zip the contents of `frontend/` (index.html, style.css, app.js, config.js and
   the other files at the top level of the zip, not the `frontend` folder itself).
3. Upload the zip. Amplify gives a URL.

### Lock CORS to your Amplify URL

After Amplify gives your URL, redeploy the backend with CORS limited to it:

```bash
ALLOWED_ORIGINS="https://main.abc123xyz.amplifyapp.com" bash aws/deploy.sh
```

`ALLOWED_ORIGINS` accepts a comma-separated list if you use more than one URL.

## Step 9 - Check the full site

Open your Amplify URL in the browser and check:

1. Dashboard loads with real Open-Meteo data after you set a location.
2. Grounds view: add a ground and refresh the page. The ground must still be
   there (it is stored in DynamoDB now).
3. Saved ground card: **Delete** removes the ground. Refresh and confirm.
4. Compare, Forecast, Trust, Map and Live views still work.

If a request fails, open the browser DevTools console:
- CORS error -> the Amplify URL is not in `ALLOWED_ORIGINS`. Repeat Step 8.
- 404 from API -> URL in `frontend/config.js` is wrong. Repeat Step 7, then
  redeploy Amplify (push to Git or upload the zip again).

## Step 10 - Record the AWS usage

Fill in `docs/HACKATHON_AWS_RECORD.md` with the date, region, stack name and
services used. Judges often ask for proof of cloud usage.

## Costs and cleanup

These services are cheap or free at small traffic:

- DynamoDB on-demand: pay per request. Very low for this app.
- Lambda: free tier covers 1 million requests per month.
- EventBridge: schedules are free at this rate.
- Amplify Hosting: free tier for build minutes and served GB. Check the
  current Amplify pricing page for limits.
- API Gateway HTTP API: very low cost per request.

Keep costs low:
- Stay in one region.
- Keep Lambda memory at 512 MB (already set).
- Set log retention to 7 days.
- Delete what you do not use.

Delete everything when done:

```bash
sam delete --stack-name clear-air-window --region ap-southeast-2
```

Then delete the Amplify app in the Amplify console if you also want to stop
frontend hosting.

## Known limits on AWS

- **Ground image upload** writes to `/tmp` inside Lambda. `/tmp` is temporary
  and disappears when the Lambda container stops. Images are still fine in the
  local app. To keep images on AWS, store them in Amazon S3 in a later step.
- **Live Cricket Analysis** charts use real Open-Meteo data for the selected
  ground. The uploaded image is only drawn locally, as before.
- **DynamoDB data stays** if you delete only the Amplify app. Delete the stack
  to remove the table too.
- **CORS**: use your Amplify URL, not `*`, when the hackathon demo is over.
- No AWS keys are stored in the project.
