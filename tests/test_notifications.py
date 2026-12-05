import asyncio
import smtplib
from datetime import UTC, datetime, timedelta
from email import policy
from email.parser import BytesParser
from uuid import uuid4

from httpx import ASGITransport, AsyncClient
from sqlalchemy import select

from app.modules.notifications.adapters.smtp import SMTPAdapter
from app.modules.notifications.models import NotificationJob
from app.modules.notifications.services.delivery import DeliveryService


async def jobs(app):
    async with app.state.session_factory() as session:
        return list(
            await session.scalars(
                select(NotificationJob).order_by(NotificationJob.created_at, NotificationJob.id)
            )
        )


class Sender:
    def __init__(self, error=None):
        self.messages = []
        self.error = error

    async def send(self, message):
        if self.error:
            raise self.error
        self.messages.append(message)
        await asyncio.sleep(0)


def delivery(app, sender):
    return DeliveryService(app.state.session_factory, app.state.settings, sender)


async def create(client, headers, booking_payload):
    response = await client.post("/meetings", json=booking_payload, headers=headers())
    assert response.status_code == 201, response.text
    return response.json()


async def test_invitation_contents_and_real_smtp(app, client, headers, booking_payload, identities):
    await create(client, headers, booking_payload)
    initial = await jobs(app)
    assert len(initial) == 1 and str(initial[0].recipient_id) == identities["participant"]
    messages = []

    async def smtp(reader, writer):
        writer.write(b"220 local-test ESMTP\r\n")
        await writer.drain()
        while raw := await reader.readline():
            command = raw.decode().strip().upper()
            if command.startswith("EHLO"):
                writer.write(b"250-local-test\r\n250 SIZE 1000000\r\n")
            elif command == "DATA":
                writer.write(b"354 End data\r\n")
                await writer.drain()
                data = []
                while (line := await reader.readline()) != b".\r\n":
                    if not line:
                        break
                    data.append(line[1:] if line.startswith(b"..") else line)
                messages.append(BytesParser(policy=policy.default).parsebytes(b"".join(data)))
                writer.write(b"250 Message accepted\r\n")
            elif command == "QUIT":
                writer.write(b"221 Bye\r\n")
                await writer.drain()
                break
            else:
                writer.write(b"250 OK\r\n")
            await writer.drain()
        writer.close()
        await writer.wait_closed()

    server = await asyncio.start_server(smtp, "127.0.0.1", 0)
    cfg = app.state.settings.model_copy(
        update={"smtp_host": "127.0.0.1", "smtp_port": server.sockets[0].getsockname()[1]}
    )
    try:
        async with server:
            assert await DeliveryService(app.state.session_factory, cfg, SMTPAdapter(cfg)).process_one()
    finally:
        server.close()
        await server.wait_closed()
    assert len(messages) == 1
    message = messages[0]
    assert message["To"].addresses[0].addr_spec == "participant@example.test"
    text = message.get_body(preferencelist=("plain",)).get_content()
    for value in [
        "Вас добавили",
        booking_payload["title"],
        "Переговорная",
        "Главный офис",
        "Europe/Moscow",
        "UTC+03:00",
    ]:
        assert value in text
    expected = datetime.fromisoformat(booking_payload["starts_at"]).astimezone(
        __import__("zoneinfo").ZoneInfo("Europe/Moscow")
    )
    assert expected.strftime("%d.%m.%Y в %H:%M") in text
    assert message.get_body(preferencelist=("html",)) is not None
    assert (await jobs(app))[0].status == "sent"
    assert not await delivery(app, Sender()).process_one()


async def test_only_new_participants_and_no_repeat_on_same_patch(
    app, client, headers, booking_payload, identities
):
    meeting = await create(client, headers, booking_payload)
    sender = Sender()
    await delivery(app, sender).process_one()
    both = [identities["participant"], identities["outsider"]]
    for _ in range(2):
        response = await client.patch(
            "/meetings/" + meeting["id"],
            json={"participant_ids": both, "title": "Обновлённая встреча"},
            headers=headers(),
        )
        assert response.status_code == 200, response.text
    rows = await jobs(app)
    assert len(rows) == 2
    assert await delivery(app, sender).process_one()
    assert not await delivery(app, sender).process_one()
    assert [m["To"].addresses[0].addr_spec for m in sender.messages] == [
        "participant@example.test",
        "outsider@example.test",
    ]
    assert "Обновлённая встреча" in str(sender.messages[1]["Subject"])


async def test_failed_booking_does_not_enqueue_and_rollback_is_atomic(app, client, headers, booking_payload):
    await create(client, headers, booking_payload)
    conflict = await client.post(
        "/meetings", json={**booking_payload, "title": "Не должна сохраниться"}, headers=headers()
    )
    assert conflict.status_code == 409
    rows = await jobs(app)
    assert len(rows) == 1 and rows[0].payload["title"] == booking_payload["title"]


async def test_smtp_failure_keeps_booking_then_retries(app, client, headers, booking_payload):
    meeting = await create(client, headers, booking_payload)
    await delivery(app, Sender(smtplib.SMTPConnectError(421, b"temporary"))).process_one()
    row = (await jobs(app))[0]
    assert row.status == "pending" and row.attempts == 1
    assert (await client.get("/meetings/" + meeting["id"], headers=headers())).status_code == 200
    async with app.state.session_factory() as session, session.begin():
        saved = await session.get(NotificationJob, row.id)
        saved.next_attempt_at = datetime.now(UTC) - timedelta(seconds=1)
    sender = Sender()
    assert await delivery(app, sender).process_one()
    row = (await jobs(app))[0]
    assert row.status == "sent" and row.attempts == 2 and len(sender.messages) == 1


async def test_temporary_recipient_rejection_is_retried(app, client, headers, booking_payload):
    await create(client, headers, booking_payload)
    rejected = smtplib.SMTPRecipientsRefused({"participant@example.test": (450, b"try later")})
    await delivery(app, Sender(rejected)).process_one()
    job = (await jobs(app))[0]
    assert job.status == "pending" and job.attempts == 1
    assert job.next_attempt_at > datetime.now(UTC)


async def test_remove_and_cancel_discard_queued_jobs(app, client, headers, booking_payload, identities):
    meeting = await create(client, headers, booking_payload)
    result = await client.patch("/meetings/" + meeting["id"], json={"participant_ids": []}, headers=headers())
    assert result.status_code == 200
    assert (await jobs(app))[0].status == "cancelled"
    assert not await delivery(app, Sender()).process_one()
    await client.patch(
        "/meetings/" + meeting["id"], json={"participant_ids": [identities["participant"]]}, headers=headers()
    )
    assert len(await jobs(app)) == 2
    await client.post("/meetings/" + meeting["id"] + "/cancel", headers=headers())
    assert all(j.status == "cancelled" for j in await jobs(app))


async def test_pending_snapshot_is_refreshed(app, client, headers, booking_payload):
    meeting = await create(client, headers, booking_payload)
    response = await client.patch(
        "/meetings/" + meeting["id"], json={"title": "Новая тема"}, headers=headers()
    )
    assert response.status_code == 200
    assert (await jobs(app))[0].payload["title"] == "Новая тема"


async def test_workers_claim_one_job_and_recover_expired_lease(app, client, headers, booking_payload):
    await create(client, headers, booking_payload)
    row = (await jobs(app))[0]
    async with app.state.session_factory() as session, session.begin():
        saved = await session.get(NotificationJob, row.id)
        saved.status = "processing"
        saved.claim_token = uuid4()
        saved.locked_until = datetime.now(UTC) - timedelta(seconds=1)
        saved.attempts = 1
    sender = Sender()
    done = await asyncio.gather(delivery(app, sender).process_one(), delivery(app, sender).process_one())
    assert sorted(done) == [False, True] and len(sender.messages) == 1
    assert (await jobs(app))[0].attempts == 2


async def test_concurrent_booking_creates_exactly_one_invitation(app, client, headers, booking_payload):
    responses = await asyncio.gather(
        *[client.post("/meetings", json=booking_payload, headers=headers()) for _ in range(8)]
    )
    assert sorted(r.status_code for r in responses) == [201] + [409] * 7
    assert len(await jobs(app)) == 1


async def test_unknown_participant_rejected_before_insert(app, client, headers, booking_payload):
    response = await client.post(
        "/meetings", json={**booking_payload, "participant_ids": [str(uuid4())]}, headers=headers()
    )
    assert response.status_code == 422 and response.json()["error"]["code"] == "unknown_participants"
    assert await jobs(app) == []


async def test_notification_management_requires_admin(app, client, headers, booking_payload):
    await create(client, headers, booking_payload)
    row = (await jobs(app))[0]
    await delivery(
        app, Sender(smtplib.SMTPRecipientsRefused({"participant@example.test": (550, b"unknown")}))
    ).process_one()
    assert (await jobs(app))[0].status == "failed"
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as http:
        assert (await http.get("/api/notifications", headers=headers())).status_code == 403
        result = await http.get("/api/notifications", headers=headers("admin"))
        assert result.status_code == 200 and result.json()[0]["status"] == "failed"
        assert (
            await http.post(f"/api/notifications/{row.id}/retry", headers=headers("admin"))
        ).status_code == 204
    assert (await jobs(app))[0].status == "pending"


async def test_email_escapes_markup_and_sanitizes_subject(app, client, headers, booking_payload):
    payload = {**booking_payload, "title": "<script>alert(1)</script>\nНовая тема"}
    await create(client, headers, payload)
    sender = Sender()
    await delivery(app, sender).process_one()
    message = sender.messages[0]
    assert "\n" not in str(message["Subject"])
    html = message.get_body(preferencelist=("html",)).get_content()
    assert "<script>" not in html and "&lt;script&gt;" in html


async def test_initial_invitation_goes_to_every_added_employee(
    app, client, headers, booking_payload, identities
):
    payload = {**booking_payload, "participant_ids": [identities["participant"], identities["outsider"]]}
    await create(client, headers, payload)
    assert len(await jobs(app)) == 2
    sender = Sender()
    service = delivery(app, sender)
    assert await service.process_one()
    assert await service.process_one()
    assert not await service.process_one()
    assert {m["To"].addresses[0].addr_spec for m in sender.messages} == {
        "participant@example.test",
        "outsider@example.test",
    }


def test_email_handles_timezone_offset_change():
    from types import SimpleNamespace

    from app.core.config import Settings
    from app.modules.notifications.services.rendering import render_invitation

    job = SimpleNamespace(
        id=uuid4(),
        email="employee@example.com",
        full_name="Получатель",
        payload={
            "title": "Переход на зимнее время",
            "starts_at": "2027-10-31T00:30:00+00:00",
            "ends_at": "2027-10-31T02:30:00+00:00",
            "timezone": "Europe/Berlin",
            "room": "Зал",
            "office": "Офис",
        },
    )
    text = render_invitation(job, Settings(_env_file=None)).get_body(preferencelist=("plain",)).get_content()
    assert "UTC+02:00" in text and "UTC+01:00" in text
