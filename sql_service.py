"""Simple FastAPI service that exposes the intent→SQL agent as an HTTP endpoint.

Run locally:
    pip install fastapi uvicorn
    uvicorn sql_service:app --host 0.0.0.0 --port 8000 --reload
"""

from typing import List, Optional, Tuple

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

from main import run_agent

app = FastAPI(title="SQL Agent Service", version="0.1.0")


class GenerateSqlRequest(BaseModel):
    query: str = Field(..., description="User natural language query")
    schema_links: Optional[List[str]] = Field(
        default=None,
        description="Optional schema hints/links passed to the SQL generator",
    )


class GenerateSqlResponse(BaseModel):
    user_intent: str
    generated_sql: Optional[Tuple[str, str]] = Field(
        default=None, description="(sql, database) tuple if available"
    )
    execution_feedback: Optional[str] = Field(
        default=None, description="Last message returned by the SQL subgraph"
    )


@app.post("/generate_sql", response_model=GenerateSqlResponse)
async def generate_sql(payload: GenerateSqlRequest) -> GenerateSqlResponse:
    try:
        user_intent, sql_state = run_agent(
            user_query=payload.query, schema_links=payload.schema_links
        )
    except Exception as exc:  # pragma: no cover - defensive
        raise HTTPException(status_code=500, detail=f"Agent failed: {exc}")

    generated_sql_list = sql_state.get("generated_sql") or []
    generated_sql = generated_sql_list[-1] if generated_sql_list else None

    messages = sql_state.get("messages") or []
    execution_feedback = None
    if messages:
        try:
            execution_feedback = messages[-1].content  # type: ignore[attr-defined]
        except Exception:
            execution_feedback = str(messages[-1])

    return GenerateSqlResponse(
        user_intent=user_intent,
        generated_sql=generated_sql,
        execution_feedback=execution_feedback,
    )
