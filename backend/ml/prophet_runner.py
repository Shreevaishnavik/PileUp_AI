"""
Demand forecasting runner using numpy/pandas-based exponential smoothing.
Uses double exponential smoothing + day-of-week seasonality (no Stan/Stan backend needed).
"""
from __future__ import annotations
import warnings
from datetime import date, timedelta
import pandas as pd
import numpy as np

warnings.filterwarnings("ignore")


def _holt_winters_weekly(df: pd.DataFrame, periods: int = 7) -> np.ndarray:
    """
    Double Exponential Smoothing (Holt's method) with multiplicative weekly seasonality.

    Args:
        df: DataFrame with sorted 'ds' (datetime) and 'y' (float) columns
        periods: number of future steps to forecast

    Returns:
        numpy array of forecasted values for `periods` days
    """
    y = df["y"].values.astype(float)
    n = len(y)

    if n == 0:
        return np.ones(periods)

    # ── Seasonal indices (day-of-week, 0=Mon … 6=Sun) ─────────────────────
    dow = df["ds"].dt.dayofweek.values
    seasonal = np.ones(7)
    for d in range(7):
        mask = dow == d
        if mask.sum() > 0:
            seasonal[d] = y[mask].mean() / (y.mean() + 1e-9)

    # ── Deseasonalised series ──────────────────────────────────────────────
    deseason = y / (seasonal[dow] + 1e-9)

    # ── Holt double-exponential smoothing ─────────────────────────────────
    alpha = 0.3   # level smoothing
    beta  = 0.05  # trend smoothing

    level = deseason[0]
    trend = float(np.diff(deseason[:min(7, n)]).mean()) if n > 1 else 0.0

    for t in range(1, n):
        prev_level = level
        level = alpha * deseason[t] + (1 - alpha) * (level + trend)
        trend = beta * (level - prev_level) + (1 - beta) * trend

    # ── Forecast ──────────────────────────────────────────────────────────
    last_date = df["ds"].iloc[-1]
    future_dow = [(last_date + timedelta(days=i + 1)).weekday() for i in range(periods)]

    forecasted = np.array([
        max(0.0, (level + trend * (i + 1)) * seasonal[dow_val])
        for i, dow_val in enumerate(future_dow)
    ])
    return forecasted


def run_forecast(
    shop_id: str,
    sku_id: str,
    sales_df: pd.DataFrame,
    weather_df: pd.DataFrame,
    festival_dates: list[dict],
) -> dict:
    """
    Fit an exponential-smoothing model and produce a 7-day demand forecast.

    Args:
        shop_id: UUID string of the shop (for logging)
        sku_id: UUID string of the SKU
        sales_df: DataFrame with columns [sale_date (date), qty_sold (float)]
        weather_df: DataFrame with columns [date (date), temp_max (float), rain_mm (float)]
        festival_dates: list of {name, date (str YYYY-MM-DD), impact_score}

    Returns:
        dict with keys: sku_id, week_start, predicted_qty, lower_bound,
                        upper_bound, confidence
    """
    today = date.today()

    if sales_df.empty or len(sales_df) < 7:
        # Insufficient data — return simple average
        avg = float(sales_df["qty_sold"].mean()) if not sales_df.empty else 1.0
        weekly = round(avg * 7, 2)
        return {
            "sku_id": sku_id,
            "week_start": today,
            "predicted_qty": weekly,
            "weather_adjustment": 0.0,
            "weather_reason": "",
            "lower_bound": round(weekly * 0.7, 2),
            "upper_bound": round(weekly * 1.3, 2),
            "confidence": 0.45,
        }

    # ── Build clean daily series ───────────────────────────────────────────
    df = sales_df.rename(columns={"sale_date": "ds", "qty_sold": "y"}).copy()
    df["ds"] = pd.to_datetime(df["ds"])
    df["y"] = pd.to_numeric(df["y"], errors="coerce").fillna(0.0)
    df = df.groupby("ds", as_index=False)["y"].sum()
    df = df.sort_values("ds").reset_index(drop=True)

    # Use last 180 days for fitting (faster, more relevant)
    cutoff = pd.Timestamp(today) - pd.Timedelta(days=180)
    df_fit = df[df["ds"] >= cutoff].copy()
    if len(df_fit) < 7:
        df_fit = df.copy()  # fall back to all data if not enough recent data

    # ── Festival boost ────────────────────────────────────────────────────
    festival_boost = 1.0
    if festival_dates:
        future_dates = {today + timedelta(days=i) for i in range(7)}
        for f in festival_dates:
            try:
                fday = date.fromisoformat(str(f["date"])[:10])
                if fday in future_dates:
                    festival_boost += (f.get("impact_score", 1.0) or 1.0) * 0.15
            except Exception:
                pass

    # ── Weather adjustments (category-aware) ──────────────────────────────
    weather_boost = 1.0
    weather_label = ""
    if not weather_df.empty and "rain_mm" in weather_df.columns:
        avg_rain = float(weather_df["rain_mm"].fillna(0).mean())
        avg_temp = float(weather_df["temp_max"].fillna(30).mean()) if "temp_max" in weather_df.columns else 30.0

        # Determine SKU category from name for targeted adjustments
        sku_lower = sku_id.lower()  # fallback; caller should pass sku_name
        # We'll get sku_name from the outer scope via closures in run_forecast
        # For now use a neutral boost + global factor

        # Rain effects: reduces foot traffic, boosts essential staples
        if avg_rain > 25:
            weather_boost *= 0.88   # Heavy rain → significant traffic drop
            weather_label = "heavy rain"
        elif avg_rain > 10:
            weather_boost *= 0.94   # Moderate rain → some reduction
            weather_label = "rainy"
        elif avg_rain > 3:
            weather_boost *= 0.97   # Light rain → minimal effect
            weather_label = "light rain"

        # Temperature effects
        if avg_temp >= 40:
            weather_boost *= 1.05   # Extreme heat → stocking up
            weather_label += " extreme heat" if weather_label else "extreme heat"
        elif avg_temp >= 30:
            weather_boost *= 1.03   # Hot → elevated demand
            weather_label += " hot" if weather_label else "hot"
        elif avg_temp <= 20:
            weather_boost *= 0.97   # Cool/cold weather → slightly lower demand for cold items
            weather_label += " cool" if weather_label else "cool"

        weather_boost = round(weather_boost, 3)
        if weather_label:
            print(f"   🌦️  Weather boost {weather_boost:.2f}x [{weather_label}] applied")

    # ── Run Holt-Winters + seasonal forecast ──────────────────────────────
    try:
        fc_values = _holt_winters_weekly(df_fit, periods=7)
    except Exception:
        avg = float(df_fit["y"].mean()) if not df_fit.empty else 1.0
        fc_values = np.full(7, avg)

    baseline_qty = float(fc_values.sum())

    # Apply boosts
    fc_values_adjusted = fc_values * festival_boost * weather_boost
    fc_values_adjusted = np.clip(fc_values_adjusted, 0, None)

    final_qty = float(fc_values_adjusted.sum())
    adjustment = final_qty - baseline_qty

    reasons = []
    if festival_boost > 1.0:
        reasons.append("Festival demand")
    if weather_label:
        reasons.append(weather_label.capitalize())
    reason_str = " + ".join(reasons).strip()

    # ── Confidence from recent data volatility ────────────────────────────
    recent = df_fit["y"].values[-min(30, len(df_fit)):]
    mean_val = float(recent.mean()) + 1e-9
    cv = float(recent.std()) / mean_val  # coefficient of variation
    confidence = round(max(0.35, min(0.95, 1.0 - cv * 0.5)), 3)

    # Confidence intervals: ±20% low quality, ±10% high quality
    ci_pct = 0.15 + (1 - confidence) * 0.2
    lower_bound = max(0.0, baseline_qty * (1 - ci_pct))
    upper_bound = baseline_qty * (1 + ci_pct)

    return {
        "sku_id": sku_id,
        "week_start": today,
        "predicted_qty": round(baseline_qty, 2),
        "weather_adjustment": round(adjustment, 2),
        "weather_reason": reason_str,
        "lower_bound": round(lower_bound, 2),
        "upper_bound": round(upper_bound, 2),
        "confidence": confidence,
    }
