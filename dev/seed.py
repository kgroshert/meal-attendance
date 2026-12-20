"""Create test users and people in the local Home Assistant.

Run once after the first start: dev/.venv/bin/python dev/seed.py
The password is only for this throwaway instance on 127.0.0.1.
"""

import asyncio

import aiohttp

URL = "http://127.0.0.1:8124"
CLIENT_ID = f"{URL}/"
PASSWORD = "meal-attendance-test"


async def main() -> None:
    async with aiohttp.ClientSession() as session:
        user = {
            "client_id": CLIENT_ID,
            "name": "Admin",
            "username": "admin",
            "password": PASSWORD,
            "language": "en",
        }
        async with session.post(f"{URL}/api/onboarding/users", json=user) as response:
            response.raise_for_status()
            code = (await response.json())["auth_code"]
        data = {"grant_type": "authorization_code", "code": code, "client_id": CLIENT_ID}
        async with session.post(f"{URL}/auth/token", data=data) as response:
            token = (await response.json())["access_token"]
        headers = {"Authorization": f"Bearer {token}"}
        for step, body in (
            ("core_config", {}),
            ("analytics", {}),
            ("integration", {"client_id": CLIENT_ID, "redirect_uri": CLIENT_ID}),
        ):
            url = f"{URL}/api/onboarding/{step}"
            async with session.post(url, json=body, headers=headers) as response:
                response.raise_for_status()

        async with session.ws_connect(f"{URL}/api/websocket") as ws:
            await ws.receive_json()
            await ws.send_json({"type": "auth", "access_token": token})
            await ws.receive_json()
            number = 0

            async def call(kind: str, **values):
                nonlocal number
                number += 1
                await ws.send_json({"id": number, "type": kind, **values})
                answer = await ws.receive_json()
                if not answer["success"]:
                    raise RuntimeError(f"{kind}: {answer['error']}")
                return answer["result"]

            ids = {}
            for name in ("member", "tablet"):
                result = await call(
                    "config/auth/create", name=name.title(), group_ids=["system-users"]
                )
                ids[name] = result["user"]["id"]
                await call(
                    "config/auth_provider/homeassistant/create",
                    user_id=ids[name],
                    username=name,
                    password=PASSWORD,
                )
            await call(
                "person/create", name="Anna", user_id=ids["member"], device_trackers=[]
            )
            await call("person/create", name="Ben", user_id=None, device_trackers=[])
    print("Created the users admin, member (Anna) and tablet")


asyncio.run(main())
