import httpx
import pytest

from services.analyst.src import main


@pytest.mark.asyncio
async def test_niche_routes_use_computed_data(monkeypatch):
    state = {"cards": 2, "niches": [{"id": "niche_1", "name": "Research", "size": 2,
                                     "trend_slope": 0.5, "trend_label": "rising"}],
             "trends": {"niche_1": {"niche_id": "niche_1", "months": []}},
             "gaps": [{"gap_id": "gap_1", "niche": "niche_1", "description": "offline research",
                       "evidence_ids": ["card_1#c0", "card_2#c0"], "strength": 2}]}
    monkeypatch.setattr(main, "state", lambda: state)
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=main.app), base_url="http://test") as client:
        niches = await client.get("/niches")
        trend = await client.get("/niches/niche_1/trend")
        gaps = await client.get("/gaps?niche=niche_1")
        missing = await client.get("/niches/unknown/trend")
    assert niches.json()["cards"] == 2
    assert trend.json()["niche_id"] == "niche_1"
    assert gaps.json()["gaps"][0]["evidence_ids"] == ["card_1#c0", "card_2#c0"]
    assert missing.status_code == 404
