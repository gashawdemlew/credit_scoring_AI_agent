# Credit Scoring Agent for MSMEs

This project is a Google ADK-based credit scoring service for MSMEs. It evaluates a micro or small business using KYC and KYB-style business data, combines an external credit score tool with a Google Search-assisted reasoning agent, and returns a validated final credit score through a FastAPI API.

The current implementation is focused on Ethiopian micro-business assessment. It uses Gemini via Google ADK, enriches scoring with live macroeconomic context through the built-in `google_search` tool, and keeps a simple local credit history to compare similar businesses over time.

## What the project does

- Accepts MSME application data in JSON form.
- Uses a parallel multi-agent workflow built with Google ADK.
- Calls an external credit scoring tool/API.
- Runs a second agent that estimates creditworthiness from business details plus Google Search results.
- Validates both outputs and adjusts the final result using historical scores from similar businesses.
- Exposes the workflow as a FastAPI endpoint.

## High-level architecture

The service has three main agents:

1. `credit_score_agent`
   Calls the custom `request_credit_score` tool, which sends the business payload to an external credit score API.

2. `self_knowledge_credit_score_generator`
   Uses Gemini and the Google ADK `google_search` tool to assess the business using internal reasoning plus current external context about Ethiopian MSME conditions.

3. `credit_score_validator`
   Takes the API score, the search-informed score, and similar historical scores, then normalizes them into a final validated score.

The first two agents run in parallel, and their outputs are merged by the validator agent.

## Main files

- [`/Users/gashawdemlew/Desktop/python_codes/other_projects/LLM_projects/credit_scoring_agent/app/main.py`](/Users/gashawdemlew/Desktop/python_codes/other_projects/LLM_projects/credit_scoring_agent/app/main.py): FastAPI app, ADK agents, scoring flow, and local history logic.
- [`/Users/gashawdemlew/Desktop/python_codes/other_projects/LLM_projects/credit_scoring_agent/app/test_payload.json`](/Users/gashawdemlew/Desktop/python_codes/other_projects/LLM_projects/credit_scoring_agent/app/test_payload.json): Sample request payload.
- [`/Users/gashawdemlew/Desktop/python_codes/other_projects/LLM_projects/credit_scoring_agent/app/credit_history.json`](/Users/gashawdemlew/Desktop/python_codes/other_projects/LLM_projects/credit_scoring_agent/app/credit_history.json): Local historical scores used for similarity-based validation.
- [`/Users/gashawdemlew/Desktop/python_codes/other_projects/LLM_projects/credit_scoring_agent/app/front_end_app.html`](/Users/gashawdemlew/Desktop/python_codes/other_projects/LLM_projects/credit_scoring_agent/app/front_end_app.html): Simple browser UI for testing the API.
- [`/Users/gashawdemlew/Desktop/python_codes/other_projects/LLM_projects/credit_scoring_agent/app/requirements.txt`](/Users/gashawdemlew/Desktop/python_codes/other_projects/LLM_projects/credit_scoring_agent/app/requirements.txt): Python dependencies.

## Input data

The API expects:

- `product_type`
- `business_info`

`business_info` can contain fields such as:

- Business region, subcity, woreda, level, sector, association type
- Number of employees
- Source of initial capital
- Starting capital, current capital, annual income, monthly income, annual profit
- Establishment year and business description
- Customer age, education level, gender, marital status, document type

These act as KYC/KYB features for credit assessment.

Example request body:

```json
{
  "product_type": "safee_micro",
  "business_info": {
    "business_region": "addis_ababa",
    "business_subcity": "Bole",
    "business_woreda": "07",
    "business_level": "startup",
    "business_number_of_employees": 3,
    "business_source_of_initial_capital": "own",
    "business_sector": "building_and_construction",
    "business_annual_income": 500000,
    "business_association_type": "own",
    "business_starting_capital": 100000,
    "business_current_capital": 200000,
    "business_annual_profit": 150000,
    "business_establishment_year": "2015",
    "business_monthly_income": 4000,
    "business_description": "small shop",
    "customer_age": 45,
    "customer_level_of_education": "bachelors",
    "customer_gender": "f",
    "customer_marital_status": "married",
    "customer_document_type": "PASSPORT"
  }
}
```

## API

### `POST /credit_score/`

Returns a validated final credit score.

Headers:

```http
Authorization: Bearer <any-non-empty-token>
Content-Type: application/json
```

Example response:

```json
{
  "final_credit_score": 671,
  "explanation": "Final score derived from API score, self-knowledge assessment, and similar historical businesses."
}
```

Example `curl`:

```bash
cd app
curl -X POST "http://127.0.0.1:8000/credit_score/" \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer test_user_123" \
  -d @test_payload.json
```

## How scoring works

1. The request is received by FastAPI.
2. Local credit history is loaded from `credit_history.json`.
3. Two agents run in parallel:
   - external credit score tool/API
   - Google Search-assisted reasoning agent
4. Similar businesses are searched in local history using matching business and customer attributes.
5. A validator agent combines:
   - API score
   - self-generated score
   - similar historical scores
6. The final score is returned and appended to local history.

## Setup

### 1. Create and activate a virtual environment

```bash
cd app
python3 -m venv .venv
source .venv/bin/activate
```

### 2. Install dependencies

```bash
pip install -r requirements.txt
```

### 3. Set environment variables

At minimum, configure:

```bash
export GOOGLE_API_KEY="your_google_api_key"
```

You should also update the external scoring endpoint in [`/Users/gashawdemlew/Desktop/python_codes/other_projects/LLM_projects/credit_scoring_agent/app/main.py`](/Users/gashawdemlew/Desktop/python_codes/other_projects/LLM_projects/credit_scoring_agent/app/main.py) by setting:

```python
CREDIT_SCORE_API_URL = "https://your-credit-score-service"
```

## Run locally

From the `app` directory:

```bash
uvicorn main:app --reload --host 0.0.0.0 --port 8000
```

Open the test UI by loading [`/Users/gashawdemlew/Desktop/python_codes/other_projects/LLM_projects/credit_scoring_agent/app/front_end_app.html`](/Users/gashawdemlew/Desktop/python_codes/other_projects/LLM_projects/credit_scoring_agent/app/front_end_app.html) in a browser, or call the API directly with `curl`.

## Dependencies

- `fastapi`
- `uvicorn`
- `pydantic`
- `httpx`
- `google-adk`
- `google-genai`

## Current limitations

- `CREDIT_SCORE_API_URL` is empty by default, so the external scoring tool will not work until configured.
- Authentication is currently a placeholder and only checks for a non-empty bearer token.
- Session storage uses `InMemorySessionService`, which is not persistent across restarts.
- Historical scoring is stored in a local JSON file and is not suitable for multi-user production workloads.
- Similarity matching currently requires exact matches on selected fields.
- The scoring logic is oriented toward Ethiopian micro-businesses and may need adaptation for other markets.

## Docker note

A Dockerfile is included in [`/Users/gashawdemlew/Desktop/python_codes/other_projects/LLM_projects/credit_scoring_agent/app/Dockerfile`](/Users/gashawdemlew/Desktop/python_codes/other_projects/LLM_projects/credit_scoring_agent/app/Dockerfile). It appears intended to run from the `app` directory as the Docker build context.

Example:

```bash
cd app
docker build -t credit-scoring-agent .
docker run -p 8000:8000 -e GOOGLE_API_KEY="$GOOGLE_API_KEY" credit-scoring-agent
```

## Suggested next improvements

- Move configuration like `CREDIT_SCORE_API_URL`, model name, and file paths into environment variables.
- Replace the mock authentication flow with real token validation.
- Persist sessions and history in a database.
- Add automated tests for the endpoint and scoring pipeline.
- Separate KYC and KYB schemas into stronger typed Pydantic models.
- Add retry, timeout, and fallback handling for the external credit score API.
