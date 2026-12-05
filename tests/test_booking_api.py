import asyncio
from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

import pytest
from sqlalchemy import insert, text
from sqlalchemy.exc import IntegrityError

from app.core.transactions import constraint_name
from app.modules.booking.models import Meeting


async def create(client, headers, payload, **changes):
    response = await client.post("/meetings", json={**payload, **changes}, headers=headers())
    assert response.status_code == 201, response.text
    return response.json()


async def test_health_and_bearer(client, headers):
    assert (await client.get("/health/live")).json() == {"status": "ok"}
    assert (await client.get("/health/ready")).status_code == 200
    result = await client.get("/offices")
    assert result.status_code == 401
    assert result.headers["www-authenticate"] == "Bearer"
    assert (await client.get("/offices", headers={"Authorization": "Bearer invalid"})).status_code == 401
    expired = headers(exp=datetime.now(UTC) - timedelta(seconds=1))
    assert (await client.get("/offices", headers=expired)).status_code == 401
    assert (await client.get("/offices", headers=headers(role="superuser"))).status_code == 401
    assert (await client.get("/offices", headers=headers(id="not-a-uuid"))).status_code == 401
    assert (await client.get("/offices", headers=headers())).status_code == 200


async def test_lifecycle_and_access(client, headers, identities, booking_payload):
    meeting = await create(client, headers, booking_payload)
    path = f"/meetings/{meeting['id']}"
    assert meeting["organizer_id"] == identities["organizer"]
    assert meeting["status"] == "confirmed"
    assert meeting["created_at"] and meeting["cancelled_at"] is None
    for identity in ["organizer", "participant", "admin"]:
        assert (await client.get(path, headers=headers(identity))).status_code == 200
    assert (await client.get(path, headers=headers("outsider"))).status_code == 404
    assert (
        await client.patch(path, json={"title": "Запрещено"}, headers=headers("participant"))
    ).status_code == 403
    assert (await client.post(path + "/cancel", headers=headers("participant"))).status_code == 403
    mine = await client.get("/meetings/me", headers=headers("participant"))
    assert [m["id"] for m in mine.json()] == [meeting["id"]]
    assert (await client.get("/meetings/me", headers=headers("outsider"))).json() == []
    # Частичная замена участников сохраняет общий UUID без конфликта составного PK.
    updated = await client.patch(
        path,
        json={
            "title": "Новое название",
            "participant_ids": [identities["participant"], identities["outsider"]],
        },
        headers=headers(),
    )
    assert updated.status_code == 200, updated.text
    assert set(updated.json()["participant_ids"]) == {identities["participant"], identities["outsider"]}
    cleared = await client.patch(path, json={"participant_ids": []}, headers=headers())
    assert cleared.status_code == 200
    assert cleared.json()["participant_ids"] == []
    assert (await client.get(path, headers=headers("participant"))).status_code == 404
    assert (
        await client.patch(path, json={"title": "Администратор"}, headers=headers("admin"))
    ).status_code == 200
    for _ in range(2):
        cancelled = await client.post(path + "/cancel", headers=headers())
        assert cancelled.status_code == 204 and cancelled.content == b""
    final = (await client.get(path, headers=headers())).json()
    assert final["status"] == "cancelled" and final["cancelled_at"]
    assert (await client.patch(path, json={"title": "Возврат"}, headers=headers())).status_code == 409
    assert (await client.get("/meetings/me", params={"status": "confirmed"}, headers=headers())).json() == []


async def test_overlap_availability_and_cancellation(client, headers, catalog, booking_payload):
    first = await create(client, headers, booking_payload)
    params = {
        "office_id": catalog["office_id"],
        "starts_at": booking_payload["starts_at"],
        "ends_at": booking_payload["ends_at"],
    }
    assert (await client.get("/rooms/available", params=params, headers=headers())).json() == []
    conflict = await client.post("/meetings", json=booking_payload, headers=headers())
    assert conflict.status_code == 409
    assert conflict.json()["error"]["code"] == "room_time_conflict"
    start = datetime.fromisoformat(booking_payload["ends_at"])
    adjacent = {
        **booking_payload,
        "starts_at": start.isoformat(),
        "ends_at": (start + timedelta(hours=1)).isoformat(),
    }
    await create(client, headers, adjacent)
    schedule = await client.get(
        f"/rooms/{catalog['room_id']}/schedule",
        params={
            "from": booking_payload["starts_at"],
            "to": adjacent["ends_at"],
        },
        headers=headers("outsider"),
    )
    assert schedule.status_code == 200 and len(schedule.json()) == 2
    assert set(schedule.json()[0]) == {"starts_at", "ends_at"}
    await client.post(f"/meetings/{first['id']}/cancel", headers=headers())
    available = await client.get(
        "/rooms/available", params={**params, "equipment": "projector"}, headers=headers()
    )
    assert [r["id"] for r in available.json()] == [catalog["room_id"]]
    assert (
        await client.get("/rooms/available", params={**params, "equipment": "unknown"}, headers=headers())
    ).json() == []
    await create(client, headers, booking_payload)


async def test_catalog_rules(client, headers, catalog, booking_payload):
    body = {"office_id": catalog["office_id"], "name": "Переговорная", "capacity": 2}
    assert (
        await client.post("/offices", json={"name": "X", "timezone": "UTC"}, headers=headers())
    ).status_code == 403
    assert (await client.post("/rooms", json=body, headers=headers())).status_code == 403
    duplicate = await client.post("/rooms", json=body, headers=headers("admin"))
    assert duplicate.status_code == 409 and duplicate.json()["error"]["code"] == "room_name_conflict"
    missing = await client.post("/rooms", json={**body, "office_id": str(uuid4())}, headers=headers("admin"))
    assert missing.status_code == 404
    await create(client, headers, booking_payload)
    path = f"/rooms/{catalog['room_id']}"
    lowered = await client.patch(path, json={"capacity": 1}, headers=headers("admin"))
    assert lowered.status_code == 409 and lowered.json()["error"]["code"] == "capacity_conflict"
    assert (await client.patch(path, json={"capacity": 2}, headers=headers("admin"))).status_code == 200
    assert (await client.patch(path, json={"is_active": False}, headers=headers("admin"))).status_code == 200
    assert (await client.get("/rooms", headers=headers())).json() == []
    assert (
        await client.get("/rooms", params={"include_inactive": True}, headers=headers())
    ).status_code == 403
    assert (
        len((await client.get("/rooms", params={"include_inactive": True}, headers=headers("admin"))).json())
        == 1
    )
    # Существующее бронирование сохраняется после деактивации.
    assert len((await client.get("/meetings/me", headers=headers())).json()) == 1
    result = await client.post("/meetings", json=booking_payload, headers=headers())
    assert result.status_code == 409 and result.json()["error"]["code"] == "room_inactive"


@pytest.mark.parametrize(
    "change",
    [
        {"title": "   "},
        {"starts_at": "2026-11-30T10:00:00"},
        {"participant_ids": ["bad-uuid"]},
        {"organizer_id": str(uuid4())},
        {"status": "confirmed"},
        {"room_id": None},
        {"participant_ids": None},
    ],
)
async def test_invalid_create(client, headers, booking_payload, change):
    response = await client.post("/meetings", json={**booking_payload, **change}, headers=headers())
    assert response.status_code == 422, response.text


async def test_business_validation_and_timezones(client, headers, booking_payload, identities):
    for people, code in [
        ([identities["organizer"]], "organizer_in_participants"),
        ([identities[k] for k in ("participant", "outsider", "admin", "extra")], "room_capacity_exceeded"),
    ]:
        response = await client.post(
            "/meetings", json={**booking_payload, "participant_ids": people}, headers=headers()
        )
        assert response.json()["error"]["code"] == code
    duplicated = [identities["participant"]] * 2
    assert (
        await client.post(
            "/meetings", json={**booking_payload, "participant_ids": duplicated}, headers=headers()
        )
    ).status_code == 422
    past = datetime.now(UTC) - timedelta(days=1)
    response = await client.post(
        "/meetings", json={**booking_payload, "starts_at": past.isoformat()}, headers=headers()
    )
    assert response.status_code == 422
    start = datetime.fromisoformat(booking_payload["starts_at"])
    with_offset = start.astimezone(__import__("datetime").timezone(timedelta(hours=3))).isoformat()
    meeting = await create(client, headers, booking_payload, starts_at=with_offset)
    assert datetime.fromisoformat(meeting["starts_at"].replace("Z", "+00:00")) == start
    assert (await client.get("/meetings/me", params={"limit": 0}, headers=headers())).status_code == 422


@pytest.mark.parametrize(
    "body", [{}, {"title": None}, {"organizer_id": str(uuid4())}, {"status": "cancelled"}]
)
async def test_invalid_patch(client, headers, booking_payload, body):
    meeting = await create(client, headers, booking_payload)
    assert (await client.patch(f"/meetings/{meeting['id']}", json=body, headers=headers())).status_code == 422


async def test_merged_period_and_failed_transfer_roll_back(client, headers, booking_payload, identities):
    first = await create(client, headers, booking_payload)
    first_start = datetime.fromisoformat(booking_payload["starts_at"])
    second = await create(
        client,
        headers,
        booking_payload,
        starts_at=(first_start + timedelta(hours=2)).isoformat(),
        ends_at=(first_start + timedelta(hours=3)).isoformat(),
    )
    path = f"/meetings/{second['id']}"
    invalid = await client.patch(path, json={"ends_at": booking_payload["starts_at"]}, headers=headers())
    assert invalid.status_code == 422
    conflict = await client.patch(
        path,
        json={
            "starts_at": booking_payload["starts_at"],
            "ends_at": booking_payload["ends_at"],
            "title": "Не должно сохраниться",
            "participant_ids": [identities["outsider"]],
        },
        headers=headers(),
    )
    assert conflict.status_code == 409
    restored = (await client.get(path, headers=headers())).json()
    assert restored["title"] == second["title"] and restored["participant_ids"] == second["participant_ids"]
    assert restored["starts_at"] == second["starts_at"]
    assert first["id"] != second["id"]


async def test_concurrent_booking_one_winner(client, headers, booking_payload):
    results = await asyncio.gather(
        *[client.post("/meetings", json=booking_payload, headers=headers()) for _ in range(8)]
    )
    assert sorted(r.status_code for r in results) == [201] + [409] * 7
    assert all(r.json()["error"]["code"] == "room_time_conflict" for r in results if r.status_code == 409)


async def test_concurrent_edits_do_not_lose_fields(client, headers, booking_payload, identities):
    meeting = await create(client, headers, booking_payload)
    path = f"/meetings/{meeting['id']}"
    results = await asyncio.gather(
        client.patch(path, json={"title": "Параллельное изменение"}, headers=headers()),
        client.patch(path, json={"participant_ids": [identities["outsider"]]}, headers=headers()),
    )
    assert [r.status_code for r in results] == [200, 200]
    saved = (await client.get(path, headers=headers())).json()
    assert saved["title"] == "Параллельное изменение"
    assert saved["participant_ids"] == [identities["outsider"]]


async def test_capacity_edit_racing_booking(client, headers, catalog, booking_payload):
    booking, capacity = await asyncio.gather(
        client.post("/meetings", json=booking_payload, headers=headers()),
        client.patch(f"/rooms/{catalog['room_id']}", json={"capacity": 1}, headers=headers("admin")),
    )
    assert (booking.status_code, capacity.status_code) in [(201, 409), (409, 200)]
    room = (await client.get(f"/rooms/{catalog['room_id']}", headers=headers())).json()
    if booking.status_code == 201:
        assert room["capacity"] >= len(booking.json()["participant_ids"]) + 1


async def test_edit_racing_cancel_does_not_revive(client, headers, booking_payload):
    meeting = await create(client, headers, booking_payload)
    path = f"/meetings/{meeting['id']}"
    edit, cancel = await asyncio.gather(
        client.patch(path, json={"title": "Последнее изменение"}, headers=headers()),
        client.post(path + "/cancel", headers=headers()),
    )
    assert edit.status_code in [200, 409] and cancel.status_code == 204
    assert (await client.get(path, headers=headers())).json()["status"] == "cancelled"


async def test_started_meeting_cannot_change(app, client, headers, booking_payload):
    meeting = await create(client, headers, booking_payload)
    now = datetime.now(UTC)
    async with app.state.session_factory() as session:
        await session.execute(
            text("UPDATE meetings SET starts_at=:s, ends_at=:e WHERE id=:id"),
            {
                "s": now - timedelta(minutes=30),
                "e": now + timedelta(minutes=30),
                "id": UUID(meeting["id"]),
            },
        )
        await session.commit()
    path = f"/meetings/{meeting['id']}"
    assert (await client.patch(path, json={"title": "X"}, headers=headers())).status_code == 409
    assert (await client.post(path + "/cancel", headers=headers("admin"))).status_code == 409


async def test_postgres_itself_rejects_overlap(app, client, headers, booking_payload, identities):
    await create(client, headers, booking_payload)
    async with app.state.session_factory() as session:
        with pytest.raises(IntegrityError) as caught:
            async with session.begin():
                await session.execute(
                    insert(Meeting).values(
                        id=uuid4(),
                        room_id=UUID(booking_payload["room_id"]),
                        organizer_id=UUID(identities["outsider"]),
                        title="Прямой INSERT",
                        starts_at=datetime.fromisoformat(booking_payload["starts_at"]),
                        ends_at=datetime.fromisoformat(booking_payload["ends_at"]),
                        status="confirmed",
                    )
                )
        assert constraint_name(caught.value) == "meetings_no_room_overlap"


async def test_transfer_to_other_room_and_inactive_room_rules(client, headers, catalog, booking_payload):
    meeting = await create(client, headers, booking_payload)
    response = await client.post(
        "/rooms",
        json={
            "office_id": catalog["office_id"],
            "name": "Вторая переговорная",
            "capacity": 4,
        },
        headers=headers("admin"),
    )
    assert response.status_code == 201
    target = response.json()["id"]
    path = f"/meetings/{meeting['id']}"
    moved = await client.patch(path, json={"room_id": target}, headers=headers())
    assert moved.status_code == 200 and moved.json()["room_id"] == target
    # Исходный зал сразу свободен на тот же интервал.
    await create(client, headers, booking_payload)
    await client.patch(f"/rooms/{target}", json={"is_active": False}, headers=headers("admin"))
    assert (
        await client.patch(path, json={"title": "Сохранённая встреча"}, headers=headers())
    ).status_code == 200
    start = datetime.fromisoformat(booking_payload["starts_at"]) + timedelta(hours=3)
    result = await client.patch(
        path,
        json={
            "starts_at": start.isoformat(),
            "ends_at": (start + timedelta(hours=1)).isoformat(),
        },
        headers=headers(),
    )
    assert result.status_code == 409 and result.json()["error"]["code"] == "room_inactive"
