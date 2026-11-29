import re

from fastapi import HTTPException
from platform_stub import create_app
from llm import suspicious, service, upstream_errors
from llm.scoring import Task

app = create_app("validators")


@app.post("/score")
async def score(task: Task):
    items = {e["evidence_id"]: e for e in task.evidence if not suspicious(e["quote"])}
    if not items:
        raise HTTPException(422, "No usable evidence")
    gates = {}
    context = {}
    text = task.idea.casefold()
    if task.group == "demand":
        response = await service("analyst", "GET", "/niches")
        niches = [n for n in response["niches"] if n["name"].casefold() in text]
        features = {
            "trend_growth": max((n["trend_slope"] for n in niches), default=0),
            "n_sources": len({e["card_id"] for e in items.values()}),
            "n_platforms": len({e["source"] for e in items.values()}),
            "complaint_count": sum(
                bool(re.search(r"\b(wish|frustrated|struggle)\b", e["quote"], re.I))
                for e in items.values()
            ),
        }
    elif task.group == "competition":
        response = await service("analyst", "GET", "/gaps")
        context["gaps"] = [
            g for g in response["gaps"] if set(g["evidence_ids"]) <= items.keys()
        ][:5]
        features = {
            "candidate_count": len({e["card_id"] for e in items.values()}),
            "gap_count": len(context["gaps"]),
        }
    elif task.group == "feasibility":
        hours = task.effort or 24 + 12 * sum(
            k in text
            for k in ("mobile", "payment", "model", "integration", "real-time")
        )
        gates["estimated_build_hours"] = hours
        features = {
            "effort_estimate_hours": hours,
            "available_hours": task.profile["hours_per_week"]
            * task.profile["weeks_available"]
            * task.profile["team_size"],
        }
        context["profile"] = {
            k: v for k, v in task.profile.items() if k not in ("user_id", "version")
        }
    else:
        blocker = next(
            (
                k
                for k in (
                    "sell stolen data",
                    "without user consent",
                    "impersonate patients",
                )
                if k in text
            ),
            None,
        )
        gates["risk_blocker"] = blocker
        features = {
            "blocker": int(bool(blocker)),
            "privacy_terms": sum(
                k in text for k in ("medical", "location", "personal data")
            ),
        }
    version = task.rubric_version
    return await service(
        "scorer",
        "POST",
        "/score",
        {
            "group": task.group,
            "run_id": task.run_id,
            "idea": task.idea,
            "evidence": list(items.values()),
            "profile": task.profile,
            "features": features,
            "gates": gates,
            "context": context,
            "rubric_version": version,
            "attempt": task.attempt,
        },
    )


upstream_errors(app)
