def score_to_grade(score: int) -> str:
    if score >= 50:
        return "A+"
    elif score >= 40:
        return "A"
    elif score >= 28:
        return "B"
    elif score >= 15:
        return "C"
    elif score >= 1:
        return "D"
    else:
        return "F"


GRADE_ORDER = ["A+", "A", "B", "C", "D", "F"]


def best_grade(grades: list[str]) -> str:
    for g in GRADE_ORDER:
        if g in grades:
            return g
    return "F"
