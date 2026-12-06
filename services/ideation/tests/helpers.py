from services.ideation.src.main import Request


def sample(**changes):
    data = {
        "profile": {"skills": ["python"], "hours_per_week": 5, "weeks_available": 8},
        "gaps": [{"gap_id": "gap-1", "evidence_ids": ["card-1#c0"]}],
        "evidence": [{
            "evidence_id": "card-1#c0", "card_id": "card-1",
            "quote": "Users report that scheduling research interviews is difficult.",
            "url": "https://example.org/card-1",
        }],
        "candidates": [{
            "id": "idea-1", "title": "Research Interview Planner",
            "description": "Help student researchers schedule interviews.",
            "target_user": "Student researchers", "gap_id": "gap-1",
            "evidence_ids": ["card-1#c0"], "estimated_hours": 20,
            "skills": ["python"],
        }],
        "budget_approved": True,
    }
    data.update(changes)
    return Request.model_validate(data)
