import asyncio
import hashlib
import hmac
import json
import math
import os
import re
import secrets
import sqlite3
import time
from pathlib import Path

from aiohttp import ClientError, ClientSession, ClientTimeout, web

from dashboard_import import collect
from light_groups import mirror_members

ROOT = Path(__file__).parent
ACTIONS = {
    "light": ["view", "on", "off", "dim", "color", "temperature"],
    "switch": ["view", "on", "off"],
    "climate": ["view", "setpoint"],
    "cover": ["view", "open", "close", "stop", "position"],
    "automation": ["view", "run", "enable", "disable"],
    "script": ["view", "run"],
}
SERVICES = {"setpoint":"set_temperature", "open":"open_cover", "close":"close_cover", "stop":"stop_cover", "position":"set_cover_position", "on": "turn_on", "off": "turn_off", "enable": "turn_on",
            "disable": "turn_off", "color": "turn_on", "temperature": "turn_on", "dim": "turn_on", "run": "turn_on"}
PAGES = ("Lights","Heating","Ventilation","EV charging","Energy","Batteries","Measurements","Media","Danfoss","Other")
ENTITY = re.compile(r"[a-z0-9_]+\.[a-z0-9_]+")
COOKIE = "__Host-mijnhuis"
now = lambda: int(time.time())


COLOR_MODES = {"hs", "xy", "rgb", "rgbw", "rgbww"}


def finite_number(value):
    return type(value) in (float, int) and -1e10 < value < 1e10


def heating_limits(state):
    attrs = state["attributes"]
    features = attrs.get("supported_features", 0)
    if type(features) is not int or not features & 1 or state["state"] in ("unknown", "unavailable", "heat_cool"):
        return None
    low, high = attrs.get("min_temp"), attrs.get("max_temp")
    step = attrs.get("target_temp_step") or 0.5
    if not all(finite_number(v) for v in (low, high, step, attrs.get("temperature"))):
        return None
    if low >= high or step < 0.001 or step > high - low:
        return None
    return low, high, step


def supported_actions(state):
    domain = state["entity_id"].partition(".")[0]
    if domain == "climate":
        return ["view","setpoint"] if heating_limits(state) else ["view"]
    if domain == "cover":
        features = state["attributes"].get("supported_features", 0)
        if type(features) is not int:
            return ["view"]
        return ["view"] + [action for bit, action in ((1,"open"), (2,"close"), (8,"stop"), (4,"position")) if features & bit]
    if domain != "light":
        return ACTIONS.get(domain, ["view"])
    attrs = state["attributes"]
    modes = set(attrs.get("supported_color_modes") or [])
    actions = ["view", "on", "off"]
    if modes & (COLOR_MODES | {"brightness", "white", "color_temp"}):
        actions.append("dim")
    if modes & COLOR_MODES:
        actions.append("color")
    low, high = attrs.get("min_color_temp_kelvin"), attrs.get("max_color_temp_kelvin")
    if "color_temp" in modes and type(low) is int and type(high) is int and 0 < low < high:
        actions.append("temperature")
    return actions


def check(ok, error=web.HTTPBadRequest):
    if not ok:
        raise error()


def label(value):
    check(isinstance(value, str) and 0 < len(value.strip()) <= 100)
    return value.strip()


def digest(value):
    return hashlib.sha256(value.encode()).hexdigest()


def derive(password, salt):
    return hashlib.scrypt(password.encode(), salt=bytes.fromhex(salt), n=2**17,
                          r=8, p=1, maxmem=256*1024**2).hex()


def permissions(db, entity, group, device):
    def get(kind, target):
        row = db.execute("SELECT actions FROM rules WHERE entity=? AND kind=? AND target=?",
                         (entity, kind, target)).fetchone()
        return set(json.loads(row[0])) if row else None
    allowed = (get("expose", "*") or set()) & (get("group", group) or set())
    limit = get("device", device)
    return allowed if limit is None else allowed & limit


def full_dashboard_selection(found, pages, states, shared):
    by_id = {s["entity_id"]: s for s in states}
    todo = list(found) + list(shared)
    todo.extend(k for k,s in by_id.items() if k.startswith("cover.") and s["attributes"].get("device_class") == "curtain")
    selected = {}
    while todo:
        entity = todo.pop()
        if entity in selected or entity not in by_id:
            continue
        state = by_id[entity]
        selected[entity] = supported_actions(state)
        pages.setdefault(entity, "Lights" if entity.startswith("light.") else "Other")
        if entity.startswith("cover.") and state["attributes"].get("device_class") == "curtain":
            pages[entity] = "Other"
        if entity.startswith("light."):
            members = state["attributes"].get("entity_id") or state.get("mirror_members", [])
            if isinstance(members,list):
                todo.extend(m for m in members if isinstance(m,str) and m.startswith("light."))
    return selected


def enable_for_group(db, entity, group, actions):
    old = db.execute("SELECT actions FROM rules WHERE entity=? AND kind='expose' AND target='*'",(entity,)).fetchone()
    exposed = set(json.loads(old[0])) if old else set()
    newly_exposed = set(actions) - exposed
    if newly_exposed:
        # Keep permissions that were previously blocked for other groups blocked.
        for other,value in db.execute("SELECT target,actions FROM rules WHERE entity=? AND kind='group' AND target!=?",(entity,group)).fetchall():
            previous = set(json.loads(value))
            if previous & newly_exposed:
                db.execute("UPDATE rules SET actions=? WHERE entity=? AND kind='group' AND target=?",
                           (json.dumps(sorted(previous-newly_exposed)),entity,other))
    db.executemany("INSERT OR REPLACE INTO rules VALUES(?,?,?,?)", [
        (entity,"expose","*",json.dumps(sorted(exposed.union(actions)))),
        (entity,"group",group,json.dumps(sorted(actions)))])


def dashboard_rows(db, states, group, device=None):
    pages=dict(db.execute("SELECT entity,page FROM pages"))
    result=[]
    for state in states:
        entity=state["entity_id"]
        actions=permissions(db, entity, group, device).intersection(supported_actions(state))
        if actions:
            result.append({"page":pages.get(entity,{"light":"Lights","climate":"Heating","media_player":"Media"}.get(entity.split(".")[0],"Other")),"entity":entity,"name":state["attributes"].get("friendly_name",entity),
                           "state":state["state"] if "view" in actions else None,"actions":sorted(actions)})
            if state.get("room"):
                result[-1]["room"] = state["room"]
            attrs = state["attributes"]
            if entity.startswith("climate.") and "view" in actions:
                for key, name in (("current_temperature","measured"), ("temperature","target")):
                    if finite_number(attrs.get(key)):
                        result[-1][name] = attrs[key]
                if "setpoint" in actions:
                    low, high, step = heating_limits(state)
                    ratio = 0.5 / step
                    increment = 0.5 if math.isclose(ratio, round(ratio), abs_tol=1e-8) else step
                    result[-1].update(minTemp=low, maxTemp=high, nativeStep=step, increment=increment)
            if "view" in actions and isinstance(attrs.get("device_class"), str):
                result[-1]["deviceClass"] = attrs["device_class"]
            if "view" in actions and entity.startswith("cover.") and type(attrs.get("current_position")) is int:
                result[-1]["position"] = attrs["current_position"]
            if "view" in actions and isinstance(attrs.get("unit_of_measurement"), str):
                result[-1]["unit"] = attrs["unit_of_measurement"]
            if "view" in actions and "dim" in actions and type(attrs.get("brightness")) is int:
                result[-1]["brightness"] = round(attrs["brightness"] * 100 / 255)
            if "view" in actions and "temperature" in actions and type(attrs.get("color_temp_kelvin")) is int:
                result[-1]["kelvin"] = attrs["color_temp_kelvin"]
            if "temperature" in actions:
                result[-1]["minKelvin"] = attrs["min_color_temp_kelvin"]
                result[-1]["maxKelvin"] = attrs["max_color_temp_kelvin"]
            if "view" in actions and "color" in actions:
                rgb = attrs.get("rgb_color")
                if isinstance(rgb, (list, tuple)) and len(rgb) == 3 and all(type(v) is int and 0 <= v <= 255 for v in rgb):
                    result[-1]["color"] = "#%02x%02x%02x" % tuple(rgb)
    visible = {r["entity"] for r in result if r["entity"].startswith("light.")}
    by_id = {s["entity_id"]:s for s in states}
    for r in result:
        if r["entity"] not in visible:
            continue
        state = by_id[r["entity"]]
        members = state["attributes"].get("entity_id") or state.get("mirror_members", [])
        if isinstance(members, list):
            children = [m for m in members if isinstance(m,str) and m in visible and m != r["entity"]]
            if children:
                r["members"] = list(dict.fromkeys(children))
    return result


PLATFORMS = ("android", "ios", "kobo", "desktop")


def read_design(db, group, platform):
    check(platform in PLATFORMS)
    row = db.execute("SELECT design FROM designs WHERE grp=? AND platform=?", (group, platform)).fetchone()
    return json.loads(row[0]) if row else {"title": "My home", "start": "", "layout": "grid", "theme": "paper" if platform == "kobo" else "sage"}


def database(path):
    db = sqlite3.connect(path)
    db.row_factory = sqlite3.Row
    db.executescript("""
    CREATE TABLE IF NOT EXISTS groups(name TEXT PRIMARY KEY);
    CREATE TABLE IF NOT EXISTS users(name TEXT PRIMARY KEY, grp TEXT NOT NULL, salt TEXT, pw TEXT,
                                      invitation TEXT, expires INTEGER);
    CREATE TABLE IF NOT EXISTS devices(id TEXT PRIMARY KEY, name TEXT, user TEXT, token TEXT UNIQUE,
                                        approved INTEGER, expires INTEGER);
    CREATE TABLE IF NOT EXISTS designs(grp TEXT, platform TEXT, design TEXT NOT NULL, PRIMARY KEY(grp,platform));
    CREATE TABLE IF NOT EXISTS import_reports(grp TEXT PRIMARY KEY, report TEXT NOT NULL);
    CREATE TABLE IF NOT EXISTS pages(entity TEXT PRIMARY KEY, page TEXT NOT NULL);
    CREATE TABLE IF NOT EXISTS rules(entity TEXT, kind TEXT, target TEXT, actions TEXT,
                                      PRIMARY KEY(entity, kind, target));
    CREATE TABLE IF NOT EXISTS attempts(bucket TEXT PRIMARY KEY, hits INTEGER, until_ts INTEGER);
    """)
    # Preserve user-defined group identities, including names that resemble translated defaults.
    with db:
        if not db.execute("SELECT 1 FROM groups LIMIT 1").fetchone():
            db.executemany("INSERT INTO groups VALUES(?)", [(name,) for name in ("Residents", "Guests", "Wall panel")])
        if db.execute("PRAGMA user_version").fetchone()[0] == 0:
            old_actions = {'bekijken': 'view', 'aan': 'on', 'uit': 'off', 'dimmen': 'dim', 'starten': 'run', 'inschakelen': 'enable', 'uitschakelen': 'disable'}
            for row in db.execute("SELECT rowid,actions FROM rules").fetchall():
                translated = [old_actions.get(action, action) for action in json.loads(row["actions"])]
                db.execute("UPDATE rules SET actions=? WHERE rowid=?", (json.dumps(translated), row["rowid"]))
            for old, new in {'Lichten': 'Lights', 'Verwarming': 'Heating', 'Ventilatie': 'Ventilation', 'Laadpaal': 'EV charging', 'Energie': 'Energy', 'Batterijen': 'Batteries', 'Metingen': 'Measurements', 'Overig': 'Other'}.items():
                db.execute("UPDATE pages SET page=? WHERE page=?", (new, old))
            db.execute("PRAGMA user_version=1")
    return db


def routes(db, ha, admin_key, admin=False, ingress_peer="172.30.32.2"):
    lock = asyncio.Lock()

    @web.middleware
    async def guard(req, handler):
        if admin:
            check(req.remote == ingress_peer, web.HTTPForbidden)
        if req.method == "POST":
            check(req.content_type == "application/json" and req.headers.get("X-Resident-Access") == "1",
                  web.HTTPForbidden)
        try:
            resp = await handler(req)
        except (ValueError, KeyError, TypeError):
            raise web.HTTPBadRequest()
        except (ClientError, TimeoutError):
            raise web.HTTPBadGateway(text="Home Assistant is unreachable")
        resp.headers.update({"Cache-Control":"no-store", "X-Content-Type-Options":"nosniff",
                             "Referrer-Policy":"no-referrer",
                             "Content-Security-Policy":"default-src 'self'; object-src 'none'; base-uri 'none'; form-action 'self'"})
        return resp

    app = web.Application(middlewares=[guard], client_max_size=16*1024)
    folder = ROOT / ("admin" if admin else "web")
    for path in folder.iterdir():
        if path.is_file():
            async def static(req, file=path):
                return web.FileResponse(file)
            app.router.add_get("/" + path.name, static)
            if path.name == "index.html":
                app.router.add_get("/", static)

    if admin:
        async def preview_client(req):
            return web.FileResponse(ROOT / "web" / "client.js")

        async def preview_style(req):
            return web.FileResponse(ROOT / "web" / "style.css")

        app.router.add_get("/preview-client.js", preview_client)
        app.router.add_get("/preview-style.css", preview_style)

        async def preview_photo(req):
            return web.FileResponse(ROOT / "web" / req.match_info["photo"])

        app.router.add_get(r"/{photo:interior\.jpg|courtyard\.jpg}", preview_photo)

    def throttle(bucket, limit):
        with db:
            db.execute("DELETE FROM attempts WHERE until_ts<=?", (now(),))
            db.execute("INSERT INTO attempts VALUES(?,1,?) ON CONFLICT(bucket) DO UPDATE SET hits=hits+1",
                       (bucket, now()+300))
            hits = db.execute("SELECT hits FROM attempts WHERE bucket=?", (bucket,)).fetchone()[0]
        check(hits <= limit, web.HTTPTooManyRequests)

    async def api(req):
        op = req.match_info["op"]
        data = await req.json()
        check(isinstance(data, dict))
        if admin:
            supplied = req.headers.get("X-Admin-Passphrase", "")
            if op == "access-mode":
                return web.json_response({"passphrase": bool(admin_key)})
            if admin_key:
                if not hmac.compare_digest(supplied.encode(), admin_key.encode()):
                    throttle("admin", 10)
                    raise web.HTTPForbidden()
            else:
                user_id = req.headers.get("X-Remote-User-Id", "")
                check(re.fullmatch(r"[a-fA-F0-9]{32}", user_id), web.HTTPForbidden)
                check(await ha.is_admin(user_id), web.HTTPForbidden)

            if op in ("design", "save-design"):
                group, platform = label(data["group"]), data["platform"]
                check(platform in PLATFORMS and db.execute("SELECT 1 FROM groups WHERE name=?", (group,)).fetchone())
                if op == "save-design":
                    draft = data["design"]
                    start = draft["start"]
                    check(isinstance(start, str) and len(start) <= 256)
                    check(draft["layout"] in ("list", "grid") and draft["theme"] in ("sage","slate","paper"))
                    design = {"title": label(draft["title"]), "start": start, "layout": draft["layout"], "theme": draft["theme"]}
                    for key, choices in {"photo": ("on", "interior", "courtyard", "off"), "shade": ("soft", "deep"), "density": ("compact", "roomy")}.items():
                        if key in draft:
                            check(draft[key] in choices)
                            design[key] = draft[key]
                    with db:
                        db.execute("INSERT OR REPLACE INTO designs VALUES(?,?,?)", (group, platform, json.dumps(design)))
                return web.json_response(read_design(db, group, platform))
            if op == "preview":
                group = label(data["group"])
                check(db.execute("SELECT 1 FROM groups WHERE name=?", (group,)).fetchone())
                return web.json_response(dashboard_rows(db, await ha.dashboard_states(), group))

            if op in ("import-dashboards", "enable-dashboard-controls"):
                group = label(data["group"])
                check(db.execute("SELECT 1 FROM groups WHERE name=?", (group,)).fetchone())
                found, pages, skipped = await ha.dashboard_controls()
                full = op == "enable-dashboard-controls"
                if full:
                    states = await ha.dashboard_states()
                    shared = {e for e,a in db.execute("SELECT entity,actions FROM rules WHERE kind='group' AND target=?", (group,)) if json.loads(a)}
                    saved_pages = dict(db.execute("SELECT entity,page FROM pages"))
                    for e in shared:
                        if e in saved_pages:
                            pages.setdefault(e, saved_pages[e])
                    found = full_dashboard_selection(found, pages, states, shared)
                entries = []
                added = 0
                with db:
                    for entity, actions in found.items():
                        existing = bool(db.execute("SELECT 1 FROM rules WHERE entity=?", (entity,)).fetchone())
                        entries.append({"entity": entity, "page": pages[entity], "actions": sorted(actions),
                                        "added": not existing})
                        if full:
                            enable_for_group(db,entity,group,actions)
                            db.execute("INSERT OR IGNORE INTO pages VALUES(?,?)",(entity,pages[entity]))
                            added += int(not existing)
                            continue
                        if existing:
                            continue
                        value = json.dumps(sorted(actions))
                        db.executemany("INSERT INTO rules VALUES(?,?,?,?)",
                                       [(entity, "expose", "*", value), (entity, "group", group, value)])
                        db.execute("INSERT OR IGNORE INTO pages VALUES(?,?)", (entity, pages[entity]))
                        added += 1
                    db.execute("INSERT OR REPLACE INTO import_reports VALUES(?,?)",
                               (group, json.dumps({"entries": entries, "time": now(), "skipped": skipped, "full": full})))
                return web.json_response({"added": added, "existing": len(found)-added, "skipped": skipped})
            if op == "config":
                states, devices = await ha.catalog()
                return web.json_response({
                    "reports": {r[0]:json.loads(r[1]) for r in db.execute("SELECT grp,report FROM import_reports")},
                    "entities": states, "groups": [r[0] for r in db.execute("SELECT name FROM groups")],
                    "devices": [dict(r) for r in db.execute("SELECT id,name,user,approved FROM devices WHERE expires>?",(now(),))],
                    "users": [dict(r) for r in db.execute("SELECT name,grp FROM users")],
                    "rules": [dict(r) | {"actions":json.loads(r["actions"])} for r in db.execute("SELECT * FROM rules")],
                    "pages":dict(db.execute("SELECT entity,page FROM pages")), "pageNames":sorted(set(PAGES) | {r[0] for r in db.execute("SELECT DISTINCT page FROM pages")}), "haDevices": devices})
            with db:
                if op == "group":
                    db.execute("INSERT OR IGNORE INTO groups VALUES(?)",(label(data["name"]),))
                elif op in ("invite","membership"):
                    user, grp = label(data["user"]), label(data["group"])
                    check(db.execute("SELECT 1 FROM groups WHERE name=?", (grp,)).fetchone())
                    if op == "membership":
                        check(db.execute("UPDATE users SET grp=? WHERE name=?", (grp,user)).rowcount)
                    else:
                        code = secrets.token_urlsafe(24)
                        check(not db.execute("SELECT 1 FROM users WHERE name=? AND pw IS NOT NULL",(user,)).fetchone())
                        db.execute("INSERT OR REPLACE INTO users VALUES(?,?,NULL,NULL,?,?)",
                                   (user,grp,digest(code),now()+86400))
                        return web.json_response({"code":code})
                elif op == "remove-user":
                    user=label(data["user"])
                    db.execute("DELETE FROM rules WHERE kind='device' AND target IN (SELECT id FROM devices WHERE user=?)",(user,))
                    db.execute("DELETE FROM devices WHERE user=?",(user,))
                    db.execute("DELETE FROM users WHERE name=?",(user,))
                elif op in ("approve","revoke"):
                    device = label(data["device"])
                    if op == "approve":
                        check(db.execute("UPDATE devices SET approved=1,expires=? WHERE id=? AND approved=0 AND expires>?",
                                         (now()+30*86400,device,now())).rowcount)
                    else:
                        db.execute("DELETE FROM devices WHERE id=?", (device,))
                        db.execute("DELETE FROM rules WHERE kind='device' AND target=?", (device,))
                elif op == "rule":
                    entity, kind, target = data["entity"],data["kind"],data["target"]
                    check(ENTITY.fullmatch(entity) and kind in ("expose","group","device"))
                    if kind=="expose":
                        check(target=="*")
                        if "page" in data:
                            check(data["page"] in PAGES or db.execute("SELECT 1 FROM pages WHERE page=?", (data["page"],)).fetchone())
                            db.execute("INSERT OR REPLACE INTO pages VALUES(?,?)",(entity,data["page"]))
                    else:
                        table, col = ("groups","name") if kind=="group" else ("devices","id")
                        check(db.execute(f"SELECT 1 FROM {table} WHERE {col}=?", (target,)).fetchone())
                    actions = data["actions"]
                    if actions is None and kind=="device":
                        db.execute("DELETE FROM rules WHERE entity=? AND kind=? AND target=?", (entity,kind,target))
                    else:
                        check(isinstance(actions,list) and set(actions)<=set(ACTIONS.get(entity.split('.')[0],["view"])))
                        db.execute("INSERT OR REPLACE INTO rules VALUES(?,?,?,?)",(entity,kind,target,json.dumps(actions)))
                else:
                    raise web.HTTPNotFound()
            return web.json_response({"ok":True})
        if op == "login":
            user, password, name = label(data["user"]), data["password"], label(data["device"])
            check(isinstance(password,str) and 16<=len(password)<=256)
            throttle("login:all",80)
            throttle("login:"+user,10)
            async with lock:
                row = db.execute("SELECT * FROM users WHERE name=?",(user,)).fetchone()
                salt = row["salt"] if row and row["salt"] else secrets.token_hex(16)
                hashed = await asyncio.to_thread(derive,password,salt)
                with db:
                    if row and row["pw"] is None:
                        check(db.execute("UPDATE users SET salt=?,pw=?,invitation=NULL WHERE name=? AND pw IS NULL AND invitation=? AND expires>?",
                              (salt,hashed,user,digest(data.get("invite","")),now())).rowcount, web.HTTPUnauthorized)
                    else:
                        check(row and hmac.compare_digest(hashed,row["pw"]),web.HTTPUnauthorized)
                    device, token = secrets.token_hex(8), secrets.token_urlsafe(32)
                    db.execute("DELETE FROM devices WHERE expires<=?",(now(),))
                    db.execute("INSERT INTO devices VALUES(?,?,?,?,0,?)",(device,name,user,digest(token),now()+900))
            res=web.json_response({"device":device})
            res.set_cookie(COOKIE,token,secure=True,httponly=True,samesite="Strict",path="/",max_age=30*86400)
            return res
        token = digest(req.cookies.get(COOKIE,""))
        row = db.execute("SELECT d.id,d.approved,u.grp FROM devices d JOIN users u ON u.name=d.user WHERE d.token=? AND d.expires>?",(token,now())).fetchone()
        check(row,web.HTTPUnauthorized)
        if op=="logout":
            with db:
                db.execute("DELETE FROM devices WHERE token=?",(token,))
            return web.json_response({"ok":True})
        check(row["approved"],web.HTTPForbidden)
        def allowed(entity):
            return permissions(db,entity,row["grp"],row["id"])
        if op in ("home", "dashboard"):
            states=await ha.dashboard_states()
            row = db.execute("SELECT d.id,u.grp FROM devices d JOIN users u ON u.name=d.user WHERE d.token=? AND d.approved=1 AND d.expires>?", (token,now())).fetchone()
            check(row,web.HTTPUnauthorized)
            rows = dashboard_rows(db, states, row["grp"], row["id"])
            if op == "dashboard":
                design = read_design(db, row["grp"], data["platform"])
                if not any(r["page"] == design["start"] for r in rows):
                    design["start"] = ""
                return web.json_response({"rows": rows, "design": design})
            return web.json_response(rows)
        if op=="act":
            entity, action=data["entity"],data["action"]
            check(ENTITY.fullmatch(entity) and action in SERVICES and action in allowed(entity),web.HTTPForbidden)
            payload={"entity_id":entity}
            domain=entity.split(".")[0]
            service=SERVICES[action]
            if action in ("dim", "color", "temperature", "open", "close", "stop", "position", "setpoint"):
                state = next((s for s in await ha.states() if s["entity_id"] == entity), None)
                row = db.execute("SELECT d.id,u.grp FROM devices d JOIN users u ON u.name=d.user WHERE d.token=? AND d.approved=1 AND d.expires>?", (token,now())).fetchone()
                check(row and action in allowed(entity), web.HTTPForbidden)
                check(state and action in supported_actions(state))
            if action == "color":
                color = data["value"]
                check(isinstance(color, str) and re.fullmatch(r"#[0-9a-fA-F]{6}", color))
                payload["rgb_color"] = [int(color[i:i+2], 16) for i in (1, 3, 5)]
            if action == "temperature":
                value = data["value"]
                attrs = state["attributes"]
                check(type(value) is int and attrs["min_color_temp_kelvin"] <= value <= attrs["max_color_temp_kelvin"])
                payload["color_temp_kelvin"] = value
            if action == "setpoint":
                value = data["value"]
                low, high, step = heating_limits(state)
                check(finite_number(value) and low <= value <= high)
                slots = (value - low) / step
                check(abs(slots - round(slots)) < 1e-6)
                payload["temperature"] = value
            if action == "position":
                value = data["value"]
                check(type(value) is int and 0 <= value <= 100)
                payload["position"] = value
            if action=="dim":
                value=data["value"]
                check(type(value) is int and 0<=value<=100)
                payload["brightness_pct"]=value
            if domain=="automation" and action=="run":
                service="trigger"
                payload["skip_condition"]=False
            await ha.call(domain,service,payload)
            return web.json_response({"ok":True})
        raise web.HTTPNotFound()
    app.router.add_post("/api/{op}",api)
    return app


class HomeAssistant:
    def __init__(self, client, token):
        self.client,self.token=client,token
        self.base="http://supervisor/core/api"
        self.mirrors = {}
        self.refresh_mirrors_at = 0
        self.rooms = {}
        self.refresh_rooms_at = 0
        self.room_lock = asyncio.Lock()

    async def is_admin(self, user_id):
        # Only the trusted Supervisor ingress listener calls this method.
        async with self.client.ws_connect(self.base+"/websocket") as ws:
            await ws.receive_json(timeout=8)
            await ws.send_json({"type":"auth", "access_token":self.token})
            check((await ws.receive_json(timeout=8))["type"]=="auth_ok", web.HTTPBadGateway)
            await ws.send_json({"id":1, "type":"config/auth/list"})
            reply=await ws.receive_json(timeout=8)
            check(reply.get("success"), web.HTTPForbidden)
            return any(user.get("id")==user_id and user.get("is_active")
                       and not user.get("system_generated")
                       and (user.get("is_owner") or "system-admin" in user.get("group_ids", []))
                       for user in reply["result"])

    async def states(self):
        async with self.client.get(self.base+"/states") as res:
            res.raise_for_status()
            return await res.json()

    async def dashboard_controls(self):
        known = {}
        for state in await self.states():
            entity = state["entity_id"]
            curtain = state["attributes"].get("device_class") == "curtain"
            known[entity] = supported_actions(state) if not entity.startswith("cover.") or curtain else ["view"]
        found, pages, skipped = {}, {}, 0
        async with self.client.ws_connect(self.base+"/websocket") as ws:
            await ws.receive_json(timeout=8)
            await ws.send_json({"type": "auth", "access_token": self.token})
            check((await ws.receive_json(timeout=8))["type"] == "auth_ok", web.HTTPBadGateway)
            await ws.send_json({"id": 1, "type": "lovelace/dashboards/list"})
            reply = await ws.receive_json(timeout=15)
            check(reply.get("success"), web.HTTPBadGateway)
            paths = {None: "Overview"}
            for dashboard in reply["result"]:
                if dashboard.get("require_admin"):
                    skipped += 1
                elif dashboard.get("url_path"):
                    paths[dashboard["url_path"]] = dashboard.get("title") or dashboard["url_path"]
            for index, path in enumerate(paths, 2):
                command = {"id": index, "type": "lovelace/config"}
                if path:
                    command["url_path"] = path
                await ws.send_json(command)
                reply = await ws.receive_json(timeout=20)
                config = reply.get("result")
                if isinstance(config, dict) and isinstance(config.get("views"), list):
                    for view in config["views"]:
                        local = {}
                        skipped += collect(view, known, local)
                        for entity, actions in local.items():
                            found.setdefault(entity, set()).update(actions)
                            pages.setdefault(entity, view.get("title") or paths[path])
                else:
                    skipped += 1
        return found, pages, skipped

    async def registries(self):
        async with self.client.ws_connect(self.base+"/websocket") as ws:
            await ws.receive_json(timeout=8)
            await ws.send_json({"type":"auth","access_token":self.token})
            check((await ws.receive_json(timeout=8))["type"]=="auth_ok",web.HTTPBadGateway)
            async def registry(i,kind):
                await ws.send_json({"id":i,"type":"config/"+kind+"/list"})
                reply=await ws.receive_json(timeout=8)
                return reply.get("result",[]) if reply.get("success") else []
            entities=await registry(1,"entity_registry")
            devices=await registry(2,"device_registry")
            areas=await registry(3,"area_registry")
        area_names = {a["area_id"]: a["name"] for a in areas}
        device_areas = {d["id"]: d.get("area_id") for d in devices}
        self.rooms = {e["entity_id"]: area_names.get(e.get("area_id") or device_areas.get(e.get("device_id"))) for e in entities}
        self.refresh_rooms_at = time.monotonic() + 300
        return entities, devices

    async def dashboard_states(self):
        states = await self.states()
        async with self.room_lock:
            if time.monotonic() >= self.refresh_rooms_at:
                try:
                    await self.registries()
                except (ClientError, TimeoutError, web.HTTPBadGateway):
                    self.refresh_rooms_at = time.monotonic() + 60
            if time.monotonic() >= self.refresh_mirrors_at:
                configs = []
                for state in states:
                    attrs = state["attributes"]
                    if not state["entity_id"].startswith("automation.") or state["state"] != "on":
                        continue
                    if not re.search(r"dimmer|light.?group", state["entity_id"]+" "+str(attrs.get("friendly_name","")), re.I):
                        continue
                    key = attrs.get("id")
                    if not isinstance(key,str) or not re.fullmatch(r"[a-zA-Z0-9_-]+",key):
                        continue
                    try:
                        async with self.client.get(self.base+"/config/automation/config/"+key) as res:
                            if res.status == 200:
                                config = await res.json()
                                if isinstance(config,dict):
                                    configs.append(config)
                    except (TimeoutError, ClientError, ValueError):
                        continue
                self.mirrors = mirror_members(configs)
                self.refresh_mirrors_at = time.monotonic() + 300
        return [s | {"room": self.rooms.get(s["entity_id"]), "mirror_members":self.mirrors.get(s["entity_id"], [])} for s in states]

    async def catalog(self):
        states=await self.states()
        entities, devices = await self.registries()
        mapping={e["entity_id"]:e.get("device_id") for e in entities}
        return [{"id":s["entity_id"],"name":s["attributes"].get("friendly_name",s["entity_id"]),
                 "device":mapping.get(s["entity_id"]),"actions":supported_actions(s)}
                for s in states], {d["id"]:d.get("name_by_user") or d.get("name") or d["id"] for d in devices}

    async def call(self,domain,service,data):
        async with self.client.post(f"{self.base}/services/{domain}/{service}",json=data) as res:
            res.raise_for_status()


async def main():
    key=json.loads(Path("/data/options.json").read_text())["beheerwachtzin"]
    if key and len(key)<16:
        raise SystemExit("Set an admin passphrase of at least 16 characters in Configuration.")
    token=os.environ["SUPERVISOR_TOKEN"]
    db=database("/data/mijnhuis.sqlite")
    async with ClientSession(headers={"Authorization":"Bearer "+token},timeout=ClientTimeout(total=12)) as client:
        ha=HomeAssistant(client,token)
        for admin,port in [(True,8099),(False,8100)]:
            runner=web.AppRunner(routes(db,ha,key,admin),access_log=None)
            await runner.setup()
            await web.TCPSite(runner,"0.0.0.0",port).start()
        await asyncio.Event().wait()


if __name__=="__main__":
    asyncio.run(main())
