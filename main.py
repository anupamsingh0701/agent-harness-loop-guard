import json
import re
from typing import Any, List, Optional, Dict
from fastapi import FastAPI
from pydantic import BaseModel, Field

app = FastAPI(title="Agent Harness Run Budget & Loop Guard")


class Step(BaseModel):
    step_number: Optional[int] = None
    tool: Optional[str] = ""
    args: Optional[Any] = None
    tokens_used: Optional[int] = 0


class HarnessRequest(BaseModel):
    budget_tokens: int
    steps: List[Step] = Field(default_factory=list)


def canonicalize_value(val: Any) -> Any:
    if isinstance(val, dict):
        res = {}
        for k, v in val.items():
            if k == "trace_id":
                continue
            res[k] = canonicalize_value(v)
        return res
    elif isinstance(val, list):
        return [canonicalize_value(x) for x in val]
    elif isinstance(val, str):
        return re.sub(r"\s+", " ", val).strip()
    else:
        return val


def canonicalize_args(args: Any) -> str:
    cleaned = canonicalize_value(args)
    return json.dumps(cleaned, sort_keys=True)


def get_step_signature(step: Step) -> tuple[str, str]:
    tool_name = step.tool or ""
    can_args_str = canonicalize_args(step.args)
    return (tool_name, can_args_str)


def check_loop(steps: List[Step]) -> tuple[bool, str]:
    if not steps:
        return False, ""

    signatures = [get_step_signature(s) for s in steps]
    n = len(signatures)

    # Rule 1: Same tool called 3 or more times in a row with functionally identical args (trailing)
    if n >= 3:
        if signatures[-1] == signatures[-2] == signatures[-3]:
            tool_name = steps[-1].tool or ""
            return (
                True,
                f"Loop detected: tool '{tool_name}' was called 3 or more times consecutively with functionally identical arguments.",
            )

    # Rule 2: Trailing 2-step cycle (A, B, A, B, A, B) repeating for 6 or more trailing steps
    if n >= 6:
        if (
            signatures[-6] == signatures[-4] == signatures[-2]
            and signatures[-5] == signatures[-3] == signatures[-1]
        ):
            tool_a = steps[-2].tool or ""
            tool_b = steps[-1].tool or ""
            return (
                True,
                f"Loop detected: 2-step repeating cycle between '{tool_a}' and '{tool_b}' detected over trailing steps.",
            )

    return False, ""


@app.post("/")
@app.post("/evaluate")
@app.post("/decide")
def evaluate_run(req: HarnessRequest) -> Dict[str, str]:
    total_tokens = sum(s.tokens_used or 0 for s in req.steps)

    # Loop rule check (a loop must halt even if budget is plenty)
    is_loop, loop_reason = check_loop(req.steps)
    if is_loop:
        return {"decision": "halt", "reason": loop_reason}

    # Budget rule check
    if total_tokens >= req.budget_tokens:
        return {
            "decision": "halt",
            "reason": f"Cumulative tokens_used ({total_tokens}) has reached or exceeded the budget ({req.budget_tokens}).",
        }

    return {
        "decision": "continue",
        "reason": f"Token usage ({total_tokens}) is under budget ({req.budget_tokens}) and no execution loop was detected.",
    }


@app.get("/health")
def health_check():
    return {"status": "ok"}
