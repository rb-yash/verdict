from datetime import datetime, timezone
import math


def temporal_weight(pub_date: datetime | None, temporal_scope: str) -> float:
    """Compute temporal relevance weight.

    - current / time_unspecified: strong decay (half-life ~6 months)
    - historical: slow decay (half-life ~5 years)
    - recurring: moderate decay (half-life ~2 years)
    - forecast: weight = 1.0 (no date-based decay)
    """
    if pub_date is None:
        return 0.5  # Unknown date — neutral weight

    now = datetime.now(timezone.utc)
    if pub_date.tzinfo is None:
        pub_date = pub_date.replace(tzinfo=timezone.utc)

    age_days = max(0, (now - pub_date).days)
    age_years = age_days / 365.25

    if temporal_scope == "forecast":
        return 1.0
    elif temporal_scope == "historical":
        half_life_years = 5.0
    elif temporal_scope == "recurring":
        half_life_years = 2.0
    else:  # "current" or "time_unspecified"
        half_life_years = 0.5

    # Exponential decay: weight = 0.5^(age / half_life)
    weight = math.pow(0.5, age_years / half_life_years)
    return max(0.1, min(1.0, weight))
