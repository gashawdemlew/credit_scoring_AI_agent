import json
import httpx
import asyncio
from datetime import datetime
from typing import Dict, Any, List, Tuple, Optional

from google.adk.agents import LlmAgent, Agent, ParallelAgent
from google.adk.tools import google_search  # Import the tool
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.genai import types
from pydantic import BaseModel, Field
from fastapi import FastAPI, HTTPException, Depends
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from fastapi.responses import JSONResponse
from typing import Annotated
from fastapi.middleware.cors import CORSMiddleware

# --- 1. Define Constants ---
APP_NAME = "multi_agent_credit_app"
USER_ID = "test_user_789"  # Replace with actual user identification logic
SESSION_ID_MULTI_AGENT = "multi_agent_session_abc"  # Consider generating unique session IDs
MODEL_NAME = "gemini-2.0-flash"
CREDIT_SCORE_API_URL = ""
CREDIT_HISTORY_FILE = "credit_history.json"
CREDIT_HISTORY_KEY = "credit_score_history"

# --- 2. Define Schemas ---

# Input schema for all agents
class MicroBusinessDetails(BaseModel):
    product_type: str = Field(description="The type of product being requested.")
    business_info: Dict[str, Any] = Field(description="Detailed business information.")

# Output schema for the self-knowledge agent
class SelfKnowledgeCreditScoreOutput(BaseModel):
    credit_score: int = Field(description="The credit score generated based on internal knowledge.")
    reasoning: str = Field(description="The reasoning behind the generated credit score.")

# Output schema for the validator agent
class ValidatedCreditScoreOutput(BaseModel):
    final_credit_score: int = Field(description="The final validated and normalized credit score.")
    explanation: str = Field(description="Explanation of how the final score was derived.")

# --- 3. Define Tools ---
async def request_credit_score(payload: Dict[str, Any]) -> Dict[str, Any]:
    """Requests a credit score from an external API."""
    print(f"\n-- Tool Call: request_credit_score(payload='{json.dumps(payload)}') --")
    try:
        async with httpx.AsyncClient() as client:
            response = await client.post(CREDIT_SCORE_API_URL, json=payload, timeout=180)
            response.raise_for_status()
            data = response.json()
            print(f"-- Tool Result: '{json.dumps(data)}' --")
            return data
    except httpx.HTTPError as e:
        error_message = f"Error calling credit score API: {e}"
        print(f"-- Tool Error: {error_message} --")
        return {"error": error_message}
    except Exception as e:
        error_message = f"An unexpected error occurred: {e}"
        print(f"-- Tool Error: {error_message} --")
        return {"error": error_message}

# --- 4. Configure Agents ---

# Agent 1: Calls the external API
credit_score_agent = LlmAgent(
    model=MODEL_NAME,
    name="credit_score_agent",
    description="Requests a credit score using an external API.",
    instruction="""You are an agent that needs to obtain a credit score for a business by calling an external API.
The user will provide the necessary business information as a JSON object.
Your goal is to call the `request_credit_score` tool with this JSON object as the payload and return the API's response.
If the tool returns a 'credit_score', output it. If it returns an 'error', output the error.
""",
    tools=[request_credit_score],
    input_schema=MicroBusinessDetails,
    output_key="api_credit_score_result",
    generate_content_config=types.GenerateContentConfig(
        temperature=0.3,
    ),
)

# Agent 2: Generates credit score based on internal knowledge and Google Search
self_knowledge_credit_score_generator = LlmAgent(
    model=MODEL_NAME,
    name="self_knowledge_credit_score_generator",
    description="Generates a credit score for Ethiopian micro-businesses based on provided micro business details and external information.",
    instruction=f"""You are an expert in assessing the creditworthiness of micro-businesses in Ethiopia.
Based on the following business details, generate a credit score between 300 and 850.
Consider factors like:
- Business Region: {MicroBusinessDetails.model_fields['business_info'].description}
- Business Level: {MicroBusinessDetails.model_fields['business_info'].description}
- Number of Employees: {MicroBusinessDetails.model_fields['business_info'].description}
- Source of Initial Capital: {MicroBusinessDetails.model_fields['business_info'].description}
- Business Sector: {MicroBusinessDetails.model_fields['business_info'].description}
- Business Annual Income: {MicroBusinessDetails.model_fields['business_info'].description}
- Business Starting Capital: {MicroBusinessDetails.model_fields['business_info'].description}
- Business Current Capital: {MicroBusinessDetails.model_fields['business_info'].description}
- Business Annual Profit: {MicroBusinessDetails.model_fields['business_info'].description}
- Establishment Year (infer business age): {MicroBusinessDetails.model_fields['business_info'].description}
- Owner's Age: {MicroBusinessDetails.model_fields['business_info'].description}
- Owner's Education Level: {MicroBusinessDetails.model_fields['business_info'].description}
- Owner's Gender: {MicroBusinessDetails.model_fields['business_info'].description}
- Owner's Marital Status: {MicroBusinessDetails.model_fields['business_info'].description}

You MUST use the `google_search` tool to get the latest information and analysis about the current macro-economic factors and specific challenges or opportunities affecting micro-businesses in Ethiopia.

Refine your initial credit score based on the information you find from the `google_search` results. Explain how these external factors influenced your final credit score.

Provide a final credit score between 300 and 850, along with a detailed explanation of your reasoning based on the provided details AND the information you gathered from the search tool (respond without listing and newline). Respond with a JSON object matching this schema:
{json.dumps(SelfKnowledgeCreditScoreOutput.model_json_schema(), indent=2)}
""",
    tools=[google_search],
    input_schema=MicroBusinessDetails,
    output_key="self_knowledge_credit_score_result",
    generate_content_config=types.GenerateContentConfig(
        temperature=0.4,  # Allow for more variation in reasoning
    ),
)

# Agent 3: Validates and normalizes the credit scores using history from session state
credit_score_validator = LlmAgent(
    model=MODEL_NAME,
    name="credit_score_validator",
    description="Validates and normalizes credit scores from API and self-knowledge assessment.",
    instruction=f"""You are an expert in validating and normalizing credit scores for micro-businesses.
You will receive credit scores from two sources: an API (api_credit_score_result) and a self-knowledge assessment (self_knowledge_credit_score_result).  You will also receive a list of historical credit scores for similar businesses (historical_scores).

Your tasks are:
1. Assess the validity of both the API score and the self-knowledge score.
2. Consider the historical credit scores for similar businesses provided in the 'historical_scores' list.  Take the average of the list and explain how these historical scores influence your validation and final score.
3. Normalize the scores to a common scale if necessary.
4. Calculate a final, validated credit score based on the API score, the self-knowledge score, and the historical credit scores (if available).  Explain your reasoning, including how you weighed each factor.
5. **Round the final calculated credit score to the nearest whole number.**

Respond with a JSON object matching this schema:
{json.dumps(ValidatedCreditScoreOutput.model_json_schema(), indent=2)}
""",
    output_key="final_validated_credit_score",
    output_schema=ValidatedCreditScoreOutput,
    generate_content_config=types.GenerateContentConfig(
        temperature=0.3,
    ),
)

# --- 5. Set up Session Management and Runners ---
session_service = InMemorySessionService()


async def read_credit_history() -> List[Dict[str, Any]]:
    """Reads credit history from the local JSON file."""
    try:
        with open(CREDIT_HISTORY_FILE, "r") as f:
            return json.load(f)
    except FileNotFoundError:
        return []
    except json.JSONDecodeError:
        print(
            f"Warning: Could not decode JSON from {CREDIT_HISTORY_FILE}. Returning empty history."
        )
        return []


async def write_credit_history(history: List[Dict[str, Any]]):
    """Writes the credit history to the local JSON file."""
    with open(CREDIT_HISTORY_FILE, "w") as f:
        json.dump(history, f, indent=4)


# Load initial history from file
#initial_history = asyncio.run(read_credit_history())

# Initialize initial_history using a startup event
initial_history: List[Dict[str, Any]] = []

session_service.create_session(
    app_name=APP_NAME,
    user_id=USER_ID,
    session_id=SESSION_ID_MULTI_AGENT,
    state={CREDIT_HISTORY_KEY: initial_history},
)

# Create runners for individual agents
validator_runner = Runner(
    agent=credit_score_validator,
    app_name=APP_NAME,
    session_service=session_service,
)

# Create a ParallelAgent
parallel_agent = ParallelAgent(
    sub_agents=[credit_score_agent, self_knowledge_credit_score_generator],
    name="credit_score_parallel_processor",
    description="Runs the API credit score agent and self-knowledge credit score generator in parallel.",
)

parallel_runner = Runner(
    agent=parallel_agent,
    app_name=APP_NAME,
    session_service=session_service,
)


# --- 6. Define Agent Interaction Logic ---
async def call_agent_and_print(
    runner_instance: Runner,
    agent_instance: Agent,
    session_id: str,
    query_data: dict,
):
    """Sends a query to the specified agent/runner and prints results."""
    print(f"\n>>> Calling Agent: '{agent_instance.name}' | Query: {json.dumps(query_data)}")

    user_content = types.Content(role="user", parts=[types.Part(text=json.dumps(query_data))])

    final_response_content = "No final response received."
    async for event in runner_instance.run_async(
        user_id=USER_ID, session_id=session_id, new_message=user_content
    ):
        if event.is_final_response() and event.content and event.content.parts:
            final_response_content = event.content.parts[0].text

    current_session = session_service.get_session(
        app_name=APP_NAME, user_id=USER_ID, session_id=session_id
    )
    print("--- Session State ---")
    print(json.dumps(current_session.state, indent=2))
    print("-" * 30)
    return final_response_content  # Return the response


def find_similar_business_scores(current_business: dict, history: List[dict]) -> List[int]:
    """
    Finds credit scores of similar businesses in the history based on key features.
    """
    similar_scores = []
    comparison_features = [
        "business_region",
        "business_starting_capital",
        "business_current_capital",
        "business_annual_income",
        "business_annual_profit",
        "business_level",
        "business_sector",
        "business_establishment_year",
        "business_source_of_initial_capital",
        "customer_level_of_education",
        "customer_gender",
        "customer_age",
        "customer_marital_status",
    ]
    for record in history:
        is_similar = True
        for feature in comparison_features:
            if (
                record.get("business_info", {}).get(feature)
                != current_business.get("business_info", {}).get(feature)
            ):
                is_similar = False
                break
        if is_similar and "credit_score" in record:
            similar_scores.append(record["credit_score"])
    return similar_scores


def self_knowaldge_extract_credit_score(json_string: str) -> Optional[int]:
    """
    Extracts the credit score from a JSON string.
    """
    try:
        json_string = json_string.strip()
        if json_string.startswith("```json"):
            json_string = json_string[8:].strip()
        if json_string.endswith("```"):
            json_string = json_string[:-3].strip()

        data = json.loads(json_string)
        credit_score = data.get("credit_score")
        if isinstance(credit_score, (int, float)):
            return int(credit_score)
        else:
            print(
                f"Warning: 'credit_score' not found or has incorrect type in: {json_string}"
            )
            return 350
    except json.JSONDecodeError:
        print(f"Warning: Could not decode JSON from: {json_string}")
        return 350
    except Exception as e:
        print(f"An unexpected error occurred during credit score extraction: {e}")
        return 350


# --- 7. FastAPI Setup ---
app = FastAPI()

@app.on_event("startup")
async def startup_event():
    global initial_history
    initial_history = await read_credit_history()
    session_service.create_session(
        app_name=APP_NAME,
        user_id=USER_ID,
        session_id=SESSION_ID_MULTI_AGENT,
        state={CREDIT_HISTORY_KEY: initial_history},
    )

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Allows all origins
    allow_credentials=True,
    allow_methods=["*"],  # Allows all methods
    allow_headers=["*"],  # Allows all headers
)

security = HTTPBearer()  # Define security scheme


async def get_current_user(
    credentials: Annotated[HTTPAuthorizationCredentials, Depends(security)]
):
    """
    Simple authentication dependency to get the current user.  In a real application,
    you would validate the token and retrieve user information from a database.
    This example just checks for a non-empty token.
    """
    if not credentials:
        raise HTTPException(status_code=401, detail="Authorization required")
    # In a real application, you would validate the token here (e.g., JWT validation)
    # and get the user ID from the token's payload.
    token = credentials.credentials
    if not token:
        raise HTTPException(status_code=401, detail="Invalid token")
    # Replace this with actual user ID retrieval from the token
    return "test_user_123"  # hardcoded user


@app.post("/credit_score/")
async def get_credit_score(
    business_details: MicroBusinessDetails,
    current_user: str = Depends(get_current_user),  # Inject the current user
):
    """
    Endpoint to get a credit score for a micro-business.
    """
    
    # 0. Get the current session.
    current_session = session_service.get_session(
        app_name=APP_NAME, user_id=USER_ID, session_id=SESSION_ID_MULTI_AGENT
    )

    # 1. Read credit history.
    historical_data = await read_credit_history()
    current_session.state[CREDIT_HISTORY_KEY] = historical_data

    # 2. Run the parallel agent
    parallel_response = await call_agent_and_print(
        parallel_runner, parallel_agent, SESSION_ID_MULTI_AGENT, business_details.dict()
    )

    # 3. Get the results from the parallel agent
    api_credit_score_result = current_session.state.get("api_credit_score_result")
    self_knowledge_credit_score_result = current_session.state.get(
        "self_knowledge_credit_score_result"
    )
    parsed_self_knowledge_credit_score_result = self_knowaldge_extract_credit_score(
        self_knowledge_credit_score_result
    )

    # 4. Extract credit scores
    api_credit_score = int(api_credit_score_result) if api_credit_score_result else None
    self_knowledge_credit_score = (
        int(parsed_self_knowledge_credit_score_result)
        if parsed_self_knowledge_credit_score_result is not None
        else None
    )

    print("self_knowledge_credit_score", self_knowledge_credit_score)

    # 5. Get historical data and find similar business scores
    historical_data = current_session.state.get(
        CREDIT_HISTORY_KEY, []
    )  # Get it from the session.
    similar_business_scores = find_similar_business_scores(
        business_details.dict(), historical_data
    )

    # 6. Prepare input for the validator agent
    validator_input = {
        "api_credit_score_result": api_credit_score,
        "self_knowledge_credit_score_result": self_knowledge_credit_score,
        "historical_scores": similar_business_scores,
    }

    # 7. Call the validator agent
    print("\n--- Calling Credit Score Validator ---")
    validator_response = await call_agent_and_print(
        validator_runner, credit_score_validator, SESSION_ID_MULTI_AGENT, validator_input
    )

    # --- 8. Append Current Result to History in Session State and Write to File ---
    current_session = session_service.get_session(
        app_name=APP_NAME, user_id=USER_ID, session_id=SESSION_ID_MULTI_AGENT
    )
    final_score_data = current_session.state.get("final_validated_credit_score")
    if final_score_data and "final_credit_score" in final_score_data:
        current_history = current_session.state.get(
            CREDIT_HISTORY_KEY, []
        )  # Get the latest history from session.

        # Load the existing history, append, and then write back.
        existing_history = await read_credit_history()  # Read the current file content
        existing_history.append(
            {
                "business_info": business_details.business_info,
                "credit_score": final_score_data["final_credit_score"],
            }
        )
        current_session.state[CREDIT_HISTORY_KEY] = (
            existing_history
        )  # Update the session state.
        await write_credit_history(
            existing_history
        )  # Write the updated history to the file.
        print("\n--- Credit History Updated in Local File and Session State ---")
    
    # Include the CORS header in the response
    headers = {"Access-Control-Allow-Origin": "*"}
    return JSONResponse(content=final_score_data, headers=headers) # Return with headers
    #return final_score_data  # Return the final credit score


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=8000)
