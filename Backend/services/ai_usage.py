"""Gemini token accounting. Never store prompts, customer text or tool arguments."""
import logging
from contextlib import contextmanager
from contextvars import ContextVar
from decimal import Decimal
from uuid import uuid4

from mysql.connector import Error as DatabaseError
from services.rates_service import get_rate
from utils.dal import DAL

logger = logging.getLogger("nova.usage")
# Standard paid text rates in USD per million tokens (input, cached input, output).
# https://ai.google.dev/gemini-api/docs/pricing
PRICES = {
    "gemini-3.5-flash-lite": ("0.30", "0.03", "2.50"),
    "gemini-embedding-001": ("0.15", "0", "0"),
}
_scope = ContextVar("ai_usage", default=None)


@contextmanager
def track_usage(dal, business_id, operation):
    """Keep nested knowledge and product searches attached to the same chat answer."""
    parent = _scope.get()
    answer_id = uuid4().hex if operation == "chat" else None
    if parent and parent[1] == business_id and operation != "chat":
        answer_id = parent[3]
    token = _scope.set((dal, business_id, operation, answer_id))
    try:
        yield
    finally:
        _scope.reset(token)


def token_counts(response):
    meta = getattr(response, "usage_metadata", None)
    prompt = getattr(meta, "prompt_token_count", None)
    if prompt is None:
        embeddings = getattr(response, "embeddings", None) or []
        counts = [getattr(getattr(e, "statistics", None), "token_count", None) for e in embeddings]
        total = getattr(meta, "total_token_count", None) if embeddings else None
        if counts and None not in counts:
            total = int(sum(counts))
        return total, 0, 0, 0
    tools = getattr(meta, "tool_use_prompt_token_count", None) or 0
    cached = getattr(meta, "cached_content_token_count", None) or 0
    thinking = getattr(meta, "thoughts_token_count", None) or 0
    output = getattr(meta, "candidates_token_count", None) or getattr(meta, "response_token_count", None) or 0
    return prompt + tools, cached, output, thinking


def estimate_usd(model, inputs, cached, outputs, thinking):
    if model not in PRICES or inputs is None or cached > inputs:
        return None
    regular, discounted, generated = map(Decimal, PRICES[model])
    return ((inputs - cached) * regular + cached * discounted + (outputs + thinking) * generated) / 1_000_000


def record_usage(response, model):
    scope = _scope.get()
    if scope is None:
        return
    dal, business_id, operation, answer_id = scope
    own_connection = dal is None  # public site previews happen before registration
    try:
        model = model.removeprefix("models/")
        counts = token_counts(response)
        cost = estimate_usd(model, *counts)
        if own_connection:
            dal = DAL()
        dal.execute(
            "INSERT INTO ai_usage (business_id, answer_id, operation, model, input_tokens, cached_tokens, "
            "output_tokens, thinking_tokens, cost_usd, recorded_at) "
            "VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,UTC_TIMESTAMP(6))",
            (business_id, answer_id, operation, model, *counts, cost))
    except Exception:
        # A missing migration or reporting outage must not retry the paid request.
        logger.warning("Could not record Gemini usage for %s", operation, exc_info=True)
    finally:
        if own_connection and dal is not None:
            dal.close()


def usage_report(dal, days):
    """UTC calendar days including today. Convert historical USD estimates at today's rate."""
    period = "recorded_at >= UTC_DATE() - INTERVAL %s DAY"
    sums = ("COUNT(*) AS calls, SUM(input_tokens) AS inputs, SUM(cached_tokens) AS cached, "
            "SUM(output_tokens) AS outputs, SUM(thinking_tokens) AS thinking, "
            "SUM(cost_usd) AS usd, COUNT(*) - COUNT(cost_usd) AS unpriced")
    try:
        rows = dal.get_table(
            f"SELECT business_id, operation, model, {sums} FROM ai_usage WHERE {period} "
            "GROUP BY business_id, operation, model ORDER BY usd DESC", (days - 1,))
        answers = dal.get_table(
            f"SELECT business_id, MAX(recorded_at) AS time_utc, {sums} FROM ai_usage "
            f"WHERE {period} AND answer_id IS NOT NULL GROUP BY business_id, answer_id "
            "ORDER BY time_utc DESC LIMIT 50", (days - 1,))
    except DatabaseError as err:
        if err.errno == 1146:
            return {"missing_table": True}
        raise
    return {"rows": rows, "answers": answers, "rate": get_rate("USD", "ILS") if rows else None,
            "prices": PRICES, "days": days}
