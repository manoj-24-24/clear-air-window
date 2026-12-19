# Clear Air Window

Find the right time. Choose the better ground.

Air quality guidance for outdoor sports teams, especially college cricket teams.

## What it does

Clear Air Window helps outdoor sports teams find relatively better times and locations for outdoor practice during periods of winter air pollution.

- Compare cricket grounds by air quality, weather, and data reliability
- View hourly practice windows with air quality and weather forecasts
- Understand data trust: source type, freshness, spatial relevance, confidence
- Get practice recommendations with explanations
- Add and manage your own cricket grounds

## Tech stack

- **Backend**: Python 3.12, FastAPI, Uvicorn, HTTPX, Pydantic
- **Frontend**: HTML, CSS, JavaScript, Chart.js
- **Data**: Open-Meteo Weather API and Air Quality API
- **Tests**: pytest, anyio

## Local run

```bash
python -m venv .venv
.venv/Scripts/pip install -r requirements.txt
.venv/Scripts/python.exe -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
```

Open http://127.0.0.1:8000

## Tests

```bash
.venv/Scripts/python.exe -m pytest -q
```

## AWS Deployment

See `docs/AWS_DEPLOY.md` for the full build-and-deploy guide.

AWS pieces in this repo:

- `aws/template.yaml` - AWS SAM template: HTTP API, API Lambda, DynamoDB table,
  and the EventBridge hourly snapshot rule + Lambda
- `scripts/build_aws.py` - builds the Linux Lambda package into `aws/dist/api`
- `aws/deploy.sh` - builds and deploys the backend stack
- `amplify.yml` - Amplify Hosting config for the `frontend/` folder
- `frontend/config.js` - set `window.CLEAR_AIR_API_BASE` to the API Gateway URL
- `docs/AWS_SETUP.md` - older console-only notes (kept for reference)

No AWS operations are performed without explicit user approval.

## Important

- Open-Meteo air-quality values are modelled forecasts, not direct monitoring station readings
- No station distance or last-reported time is fabricated
- Recommendations are relative comparisons, not medical safety guarantees
- All data limitations are clearly communicated to users