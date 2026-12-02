WEIGHTS = {"rules": 0.40, "ml": 0.30, "llm": 0.30}


def verdict_for(score: int) -> str:
    return "phishing" if score >= 60 else "suspicious" if score >= 30 else "safe"


def combine(parts: dict) -> dict:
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
    return {"score": score, "verdict": verdict_for(score), "confidence": confidence, "breakdown": breakdown}