import pytest

from app.config import FACTORS
from app.models.api import Factor
from app.services.questions import seller_questions
from app.services.scoring import rubric, score_report
from app.services.tags import best_for_tags


def factors(score=4):
    return {key: {"value": 8, "unit": "hours", "source": "observed", "score": score} for key in FACTORS}


def test_scoring_excludes_missing_and_zero_is_a_score():
    data = {"water_supply": {"score": 0}, "noise": {"score": 4}, "security": {"score": None}}
    result = score_report(data)
    assert result["overallScore"] == 2
    assert result["coverage"] == 2 / 7
    assert len(result["missingFactors"]) == 5
    assert score_report({})["overallScore"] is None
    assert set(rubric()["factors"]) == set(FACTORS)


def test_tags_require_every_factor_and_explain_reasons():
    assert len(best_for_tags(factors())) == 3
    data = factors()
    del data["security"]
    assert [t["tag"] for t in best_for_tags(data)] == ["good_for_working_professionals"]
    data["power_backup"]["score"] = 3
    assert best_for_tags(data) == []


def test_questions_use_actual_values_and_missing_factors():
    data = factors()
    assert seller_questions(data) == []
    data["water_supply"]["score"] = 2
    del data["noise"]
    questions = seller_questions(data)
    assert len(questions) == 2
    assert "8 hours" in questions[0]
    assert "not assessed" in questions[1]


def test_factor_requires_source_and_resident_count():
    with pytest.raises(ValueError):
        Factor(score=4)
    with pytest.raises(ValueError):
        Factor(score=4, source="resident_reported")
