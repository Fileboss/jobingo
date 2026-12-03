"""The model's ratings as the score_offer task answers them, for the fake client."""

from jobingo.llm.tasks.score_offer import CriterionRating


def rated(*ratings: float | None) -> list[CriterionRating]:
    """One rating per criterion, in the order of the objectives: c1, c2, …"""
    return [
        CriterionRating(id=f"c{index}", rating=rating)
        for index, rating in enumerate(ratings, start=1)
    ]
