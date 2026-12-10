# Runs INSIDE the homeassistant container (stdin). TOKEN and CFG are substituted by push.sh.
import asyncio, json, websockets
TOKEN = "__TOKEN__"; URL = "proiettore-stelle"
CFG = json.loads(r'''__CFG__''')
async def main():
    async with websockets.connect("ws://localhost:8123/api/websocket", max_size=None) as ws:
        await ws.recv(); await ws.send(json.dumps({"type": "auth", "access_token": TOKEN}))
        assert json.loads(await ws.recv())["type"] == "auth_ok"
        n = 0
        async def call(**m):
            nonlocal n; n += 1; await ws.send(json.dumps({"id": n, **m}))
            while True:
                r = json.loads(await ws.recv())
                if r.get("id") == n: return r
        r = await call(type="lovelace/dashboards/list")
        if not any(d["url_path"] == URL for d in r["result"]):
            r = await call(type="lovelace/dashboards/create", url_path=URL, title="Proiettore", icon="mdi:star-shooting",
                           show_in_sidebar=True, require_admin=False, mode="storage")
            print("create", r["success"], r.get("error"))
        r = await call(type="lovelace/config/save", url_path=URL, config=CFG)
        print("save", r["success"], r.get("error"))
asyncio.run(main())
