"""What a user reads when the model cannot be called: why, and who can fix it."""

import json

from fastapi.responses import JSONResponse

from jobingo.llm.client import LLMValidationError, Usage
from jobingo.llm.journal import LLMBudgetExceeded
from jobingo_api.llm_errors import llm_refusal, not_configured


def _message(response: JSONResponse | None) -> str:
    assert response is not None
    message: str = json.loads(bytes(response.body))["message"]
    return message


def test_a_daily_cap_says_when_to_retry_and_who_can_raise_it():
    message = _message(llm_refusal(LLMBudgetExceeded("day")))
    assert "du jour" in message and "tous les comptes" in message
    assert "Réessayez demain" in message and "personne qui gère Jobingo" in message


def test_a_monthly_cap_says_who_can_raise_it():
    message = _message(llm_refusal(LLMBudgetExceeded("month")))
    assert "du mois" in message and "LLM_MONTHLY_BUDGET_USD" in message


def test_no_key_says_who_has_to_set_it():
    message = _message(not_configured())
    assert "personne qui gère Jobingo" in message and "ANTHROPIC_API_KEY" in message


def test_an_unusable_answer_says_the_input_is_kept():
    error = LLMValidationError("bad", model="m", usage=Usage(), request={})
    message = _message(llm_refusal(error))
    assert "saisie est conservée" in message


def test_any_other_error_is_not_a_model_refusal():
    assert llm_refusal(ValueError("x")) is None
