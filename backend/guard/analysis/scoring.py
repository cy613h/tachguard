WEIGHTS = {"rules": 0.40, "ml": 0.30, "llm": 0.30}
FLOOR = 65   # a critical red flag guarantees at least this score


def verdict_for(score: int) -> str:
    return "phishing" if score >= 60 else "suspicious" if score >= 30 else "safe"


def combine(parts: dict, floor=None) -> dict:
    """parts like {"rules": 55, "ml": None, "llm": 80}. Missing parts are skipped."""
    active = {k: v for k, v in parts.items() if v is not None}
    total_w = sum(WEIGHTS[k] for k in active)
    score = round(sum(WEIGHTS[k] * v for k, v in active.items()) / total_w)

    if len(active) > 1:
        confidence = max(40, 100 - (max(active.values()) - min(active.values())))
    else:
        confidence = 55   # only one opinion available

    breakdown = [
        {"source": k, "score": v, "weight": round(WEIGHTS[k] / total_w * 100)}
        for k, v in active.items()
    ]

    if floor and score < floor:
        breakdown.append({"source": "safety_floor", "score": floor, "weight": 0})
        score = floor
        confidence = max(confidence, 75)

    return {"score": score, "verdict": verdict_for(score), "confidence": confidence, "breakdown": breakdown}


def fallback_explanation(signals: list, verdict: str, score: int) -> str:
    """Plain-English summary used when the AI is unavailable."""
    if not signals:
        return (f"No red flags were found by the rule-based checks, so this was rated {verdict} "
                f"({score}/100). The AI analysis was unavailable.")
    order = {"high": 0, "medium": 1, "low": 2}
    top = [s["label"] for s in sorted(signals, key=lambda s: order.get(s["severity"], 3))[:3]]
    return (f"Rated {verdict} ({score}/100) mainly because: " + "; ".join(top) +
            ". The AI analysis was unavailable, so this is based on rule-based checks only.")