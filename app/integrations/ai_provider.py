"""Provider-neutral, local-tested AI boundary. Not wired into live routes."""
import asyncio
import json
import math
from typing import Literal, Protocol
from pydantic import BaseModel, ConfigDict, Field, ValidationError
from app.modules.evaluation.service import EvaluationReport

class ProviderUnavailable(RuntimeError):
    """Safe, generic provider failure; no provider body or private data."""

class ProviderNotSent(RuntimeError):
    """Adapter guarantees no request was dispatched; safe to retry once."""

DECODE_FAILURE_CODES = frozenset({"response_size", "malformed_json", "schema_count",
                                  "schema_length", "schema_missing", "schema_extra",
                                  "schema_type", "schema_other"})


class InvalidProviderOutput(ValueError):
    """Provider output failed the contract; optional fixed, non-content category."""
    def __init__(self, message, validation_code=None):
        super().__init__(message)
        self.validation_code = validation_code if validation_code in DECODE_FAILURE_CODES else None

class Turn(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, frozen=True)
    sequence: int = Field(ge=0, le=5)
    speaker: Literal["ai", "candidate"]
    content: str = Field(min_length=1, max_length=4000)

class PracticeContext(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, frozen=True, str_strip_whitespace=True)
    role: str = Field(min_length=1, max_length=150)
    level: Literal["student", "entry", "mid", "senior"]
    language: Literal["en", "ur"]
    turns: tuple[Turn, ...] = Field(max_length=6)

class QuestionOutput(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, str_strip_whitespace=True)
    question: str = Field(min_length=5, max_length=500)

class AIProvider(Protocol):
    async def generate(self, request: dict) -> str:
        """Return raw JSON. Honor cancellation; never execute transcript instructions."""
        ...

def _context(context: PracticeContext, operation: str) -> dict:
    expected = [(i, "ai" if i % 2 == 0 else "candidate") for i in range(len(context.turns))]
    actual = [(turn.sequence, turn.speaker) for turn in context.turns]
    if actual != expected or any(not t.content.strip() for t in context.turns):
        raise ValueError("Invalid transcript")
    if len(context.turns) not in ((0, 2, 4) if operation == "question" else (6,)):
        raise ValueError("Invalid transcript length for operation")
    return context.model_dump(mode="json")

def _unique_pairs(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Duplicate JSON key")
        result[key] = value
    return result

def _reject_constant(_value):
    raise ValueError("Non-finite JSON number")

def _decode(raw, model):
    def invalid(code):
        return InvalidProviderOutput("Invalid structured AI response", validation_code=code)
    try:
        if not isinstance(raw, str) or len(raw) > 32768 or len(raw.encode("utf-8")) > 32768:
            raise invalid("response_size")
        parsed = json.loads(raw, object_pairs_hook=_unique_pairs, parse_constant=_reject_constant)
    except InvalidProviderOutput:
        raise
    except (ValueError, TypeError, RecursionError):
        raise invalid("malformed_json") from None
    try:
        return model.model_validate(parsed)
    except ValidationError as exc:
        # Pydantic messages/locations/inputs may contain provider text. Only
        # compare known library error types; never log the error structure.
        types = {row.get("type") for row in exc.errors(
            include_input=False, include_context=False, include_url=False)}
        if types & {"too_short", "too_long"}:
            code = "schema_count"
        elif types & {"string_too_short", "string_too_long"}:
            code = "schema_length"
        elif "missing" in types:
            code = "schema_missing"
        elif "extra_forbidden" in types:
            code = "schema_extra"
        elif types & {"string_type", "list_type", "dict_type", "model_type", "bool_type", "int_type", "float_type"}:
            code = "schema_type"
        else:
            code = "schema_other"
        raise invalid(code) from None
    except (ValueError, TypeError, RecursionError):
        raise invalid("schema_other") from None

class AIGateway:
    """One application-loop instance; no database, secrets, billing or network here."""
    def __init__(self, provider: AIProvider, *, timeout: float = 15.0, max_in_flight: int = 4):
        if not math.isfinite(timeout) or not 0 < timeout <= 60:
            raise ValueError("Invalid provider timeout")
        if type(max_in_flight) is not int or not 1 <= max_in_flight <= 32:
            raise ValueError("Invalid concurrency limit")
        self._provider = provider
        self._timeout = timeout
        self._slots = asyncio.BoundedSemaphore(max_in_flight)

    async def _call(self, operation, context, model):
        request = {"operation": operation, "context": _context(context, operation),
                   "response_schema": model.model_json_schema()}
        if self._slots.locked():
            raise ProviderUnavailable("AI capacity temporarily unavailable")
        async with self._slots:
            try:
                async with asyncio.timeout(self._timeout):
                    try:
                        raw = await self._provider.generate(request)
                    except ProviderNotSent:
                        # Only a positively confirmed pre-dispatch failure is retried.
                        raw = await self._provider.generate(request)
            except TimeoutError:
                raise ProviderUnavailable("AI request timed out") from None
            except Exception:
                raise ProviderUnavailable("AI provider unavailable") from None
            return _decode(raw, model)

    async def question(self, context: PracticeContext) -> QuestionOutput:
        result = await self._call("question", context, QuestionOutput)
        normalize = lambda text: " ".join(text.casefold().split())
        if any(normalize(turn.content) == normalize(result.question)
               for turn in context.turns if turn.speaker == "ai"):
            raise InvalidProviderOutput("Repeated interview question")
        return result

    async def evaluate(self, context: PracticeContext) -> EvaluationReport:
        report = await self._call("evaluation", context, EvaluationReport)
        if any(item.evidence not in context.turns[item.sequence].content for item in report.answers):
            raise InvalidProviderOutput("Evaluation evidence not in transcript")
        return report
