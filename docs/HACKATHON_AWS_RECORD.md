# Hackathon AWS Usage Record

Use this file to record every AWS operation you do for the hackathon.
Judges often ask for proof of cloud usage. Fill one row per operation.

## Rules for recording

- Record the operation right after you do it.
- Never put secrets (keys, passwords, tokens) in this file.
- Keep the region the same for all resources (recommended: us-west-2).
- Stay inside your budget alert limit.

## Record table

| # | Date | Service | Operation | Region | Resource name | Purpose | Cost note | Reversible? | Notes |
|---|------|---------|-----------|--------|---------------|---------|-----------|-------------|-------|
| 1 | | AWS Billing | Create budget alert | us-west-2 | sardi-sathi-budget | Protect credits | Free | Yes | 20 USD monthly, alerts at 50/80/100% |
| 2 | | IAM | Create user | us-west-2 | sardi-sathi-app | App identity | Free | Yes | Least privilege |
| 3 | | Amazon Bedrock | Request model access | us-west-2 | (model id) | AI answers | Per 1k tokens | Yes | Status: Access granted |
| 4 | | AWS Lambda | Create function | us-west-2 | sardi-sathi-api | Backend | Pay per request | Yes | Handler: lambda_handler.handler |
| 5 | | API Gateway | Create HTTP API | us-west-2 | sardi-sathi-http-api | Public API | Pay per request | Yes | Route ANY /{proxy+} |
| 6 | | AWS Amplify | Host web app | us-west-2 | sardi-sathi-web | Frontend | Free tier | Yes | App root: frontend |
| 7 | | Amazon DynamoDB | Create table | us-west-2 | sardi-profiles | Profiles | On-demand | Yes | Phase 5 |
| 8 | | Amazon DynamoDB | Create table | us-west-2 | sardi-community-reports | Community notes | On-demand | Yes | Phase 5 |
| 9 | | Amazon Cognito | Create user pool | us-west-2 | sardi-sathi-users | Sign-in | Free tier | Yes | Optional |
| 10 | | CloudWatch | Set log retention | us-west-2 | /aws/lambda/clear-air-window-api, /aws/lambda/clear-air-window-snapshot | Logs | Low | Yes | 7 days |
| 11 | | Amazon DynamoDB | Create table (single table) | us-west-2 | clear-air-window-data (from stack) | Grounds, plans, snapshots | Pay per request | Yes | pk/sk keys, TTL on `ttl` |
| 12 | | EventBridge | Create schedule | us-west-2 | clear-air-window-hourly-snapshot | Hourly forecast snapshots | Free tier | Yes | rate(1 hour), target clear-air-window-snapshot |
| 13 | | AWS Lambda | Create function | us-west-2 | clear-air-window-snapshot | Hourly Open-Meteo snapshot job | Pay per request | Yes | Handler backend.snapshot_handler.handler |

## Cost summary

- Total spent so far: ____ USD
- Credits remaining: ____ USD
- Last checked: ____ (date)

## Security notes

- No AWS keys committed to the repo.
- Lambda uses an IAM role, not long-lived keys.
- CORS locked to the Amplify domain in production.
- Community reports are labeled as community reports, not official data.
- AI never diagnoses or prescribes.
