"""What a user reads when the model cannot be called: why, and who can fix it."""

import json

import pytest
from fastapi.responses import JSONResponse

from jobingo.llm.client import LLMValidationError, Usage
from jobingo.llm.journal import LLMBudgetExceeded
from jobingo_api.llm_errors import llm_refusal, not_configured


def _message(response: JSONResponse | None) -> str:
    assert response is not None
    message: str = json.loads(bytes(response.body))["message"]
    return message


@pytest.mark.parametrize(
    ("response", "says"),
    [
        (
            llm_refusal(LLMBudgetExceeded("day")),
            ["du jour", "tous les comptes", "Réessayez demain", "personne qui gère Jobingo"],
        ),
        (llm_refusal(LLMBudgetExceeded("month")), ["du mois", "LLM_MONTHLY_BUDGET_USD"]),
        (not_configured(), ["personne qui gère Jobingo", "ANTHROPIC_API_KEY"]),
        (
            llm_refusal(LLMValidationError("bad", model="m", usage=Usage(), request={})),
            ["saisie est conservée"],
        ),
    ],
    ids=["daily cap", "monthly cap", "no key", "unusable answer"],
)
def test_a_refusal_says_why_and_who_can_fix_it(response: JSONResponse | None, says: list[str]):
    message = _message(response)
    assert all(part in message for part in says), message


def test_any_other_error_is_not_a_model_refusal():
    assert llm_refusal(ValueError("x")) is None
