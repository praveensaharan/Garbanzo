"""Server-side calls to the Perxona Connect API (secret key stays here)."""

from __future__ import annotations

import httpx

_motions: dict[str, list[dict]] = {}


async def avatar_motions(base_url: str, secret: str, avatar_id: str, legacy: bool = False) -> list[dict]:
    """The avatar's motion catalogue, grouped by its `category:` tag (idle, talking, listening, emotion, error)."""
    if not (secret and avatar_id):
        return []
    if avatar_id in _motions:
        return _motions[avatar_id]
    async with httpx.AsyncClient(timeout=8) as client:
        resp = await client.get(
            f"{base_url}/api/v1/connect/assets/avatars/{avatar_id}/motions",
            params={"page": 1, "size": 100},
            headers={"X-Connect-Key": secret, **({"X-Legacy-Presenter": "1"} if legacy else {})},
        )
        resp.raise_for_status()
        items = resp.json().get("items", [])
    motions = [
        {
            "id": m.get("motion_id"),
            "name": m.get("name"),
            "category": next((t[9:] for t in m.get("tags", []) if t.startswith("category:")), ""),
        }
        for m in items
    ]
    _motions[avatar_id] = motions
    return motions
