from app.config import FACTORS, QUESTION_THRESHOLD

TEMPLATES = {
    "water_supply": "What is the daily supply schedule and alternative water source?",
    "power_backup": "Which loads are covered and for how many hours?",
    "cleanliness": "How often are common areas cleaned and waste removed?",
    "drainage_waterlogging": "What waterlogging incidents occurred during the last monsoon?",
    "noise": "How does noise change across daytime, evening and night?",
    "security": "How are visitors checked and security incidents recorded?",
    "amenities_commute": "Which essential amenities and transit options are accessible?",
}


def seller_questions(factors):
    questions = []
    for key in FACTORS:
        factor = factors.get(key, {})
        score = factor.get("score")
        if score is None or score < QUESTION_THRESHOLD:
            evidence = "not assessed" if score is None else f"score {score}/5; recorded value {factor.get('value')} {factor.get('unit', '')}"
            questions.append(f"{key} ({evidence}): {TEMPLATES[key]}")
    return questions
