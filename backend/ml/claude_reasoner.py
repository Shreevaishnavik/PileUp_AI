"""
Claude Sonnet integration for demand forecast reasoning and adjustment.
"""
from __future__ import annotations
import json
import os
import sentry_sdk
from datetime import date
from typing import Optional
import anthropic

ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY", "")
MODEL = "claude-sonnet-4-20250514"


async def adjust_with_claude(
    shop_id: str,
    city: str,
    language: str,
    forecasts: list[dict],
    festival_context: list[dict],
    weather_summary: str,
) -> list[dict]:
    """
    Send Prophet forecasts to Claude for cultural/seasonal adjustment.

    Each forecast dict must have: sku_id, sku_name, predicted_qty,
    lower_bound, upper_bound, current_stock.

    Returns the same list with claude_adjustment and claude_reason populated.
    """
    if not forecasts:
        return forecasts

    today_str = date.today().isoformat()
    festivals_str = ", ".join(f["name"] for f in festival_context) if festival_context else "None"

    forecasts_json = json.dumps([
        {
            "sku_id": f["sku_id"],
            "sku_name": f.get("sku_name", ""),
            "predicted_qty": f["predicted_qty"],
            "current_stock": f.get("current_stock", 0),
        }
        for f in forecasts
    ], indent=2)

    prompt = f"""You are an inventory analyst for a kirana shop in {city}.
Today is {today_str}. Upcoming festivals this week: {festivals_str}.
7-day weather forecast: {weather_summary}.
Here are Prophet's demand predictions for each SKU:

{forecasts_json}

For each SKU, return a JSON array with:
- sku_id
- adjusted_qty (integer — your final recommendation)
- adjustment_delta (difference from Prophet's number, can be 0)
- reason (one plain sentence in {language}, max 12 words)

Rules:
- Only adjust when you have strong festival/weather/cultural signal.
- Do not adjust without reason. If no strong signal, set adjustment_delta=0.
- Return ONLY valid JSON, no prose, no markdown fences."""

    client = anthropic.Anthropic(api_key=ANTHROPIC_API_KEY)

    try:
        message = client.messages.create(
            model=MODEL,
            max_tokens=2048,
            messages=[{"role": "user", "content": prompt}],
        )
        raw = message.content[0].text.strip()

        # Strip markdown fences if present
        if raw.startswith("```"):
            raw = raw.split("```")[1]
            if raw.startswith("json"):
                raw = raw[4:]

        adjustments: list[dict] = json.loads(raw)
        adj_map = {a["sku_id"]: a for a in adjustments}

        enriched = []
        for fc in forecasts:
            adj = adj_map.get(fc["sku_id"])
            if adj:
                fc["claude_adjustment"] = float(adj.get("adjustment_delta", 0))
                fc["claude_reason"] = adj.get("reason", "")
            else:
                fc["claude_adjustment"] = 0.0
                fc["claude_reason"] = ""
            enriched.append(fc)

        return enriched

    except json.JSONDecodeError as e:
        sentry_sdk.capture_exception(e)
        for fc in forecasts:
            fc.setdefault("claude_adjustment", 0.0)
            fc.setdefault("claude_reason", "")
        return forecasts
    except Exception as e:
        sentry_sdk.capture_exception(e)
        for fc in forecasts:
            fc.setdefault("claude_adjustment", 0.0)
            fc.setdefault("claude_reason", "")
        return forecasts
