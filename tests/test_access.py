import sys
import unittest
from pathlib import Path
from aiohttp.test_utils import TestClient, TestServer

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"host"))
from server import COOKIE, database, routes


class FakeHA:
    def __init__(self):
        self.calls=[]
    async def states(self):
        return [{"entity_id":"light.test","state":"off","attributes":{"friendly_name":"Test light","supported_color_modes":["rgb","color_temp"],"min_color_temp_kelvin":2200,"max_color_temp_kelvin":6000}},
                {"entity_id":"sensor.private","state":"secret","attributes":{}}]
    async def dashboard_states(self):
        states = await self.states()
        return [s | {"room": "Living room"} for s in states]
    async def is_admin(self, user_id):
        return user_id == "a"*32
    async def catalog(self):
        return [],{}
    async def call(self,domain,service,data):
        self.calls.append((domain,service,data))


class AccessTest(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.db=database(":memory:")
        self.ha=FakeHA()
        self.headers={"X-Resident-Access":"1","X-Admin-Passphrase":"test-admin"}
        self.public=TestClient(TestServer(routes(self.db,self.ha,"test-admin")))
        self.admin=TestClient(TestServer(routes(self.db,self.ha,"test-admin",True,"127.0.0.1")))
        for c in (self.public,self.admin):
            await c.start_server()
    async def asyncTearDown(self):
        await self.public.close()
        await self.admin.close()
        self.db.close()

    async def post(self,client,op,body,expected=200):
        response=await client.post("/api/"+op,json=body,headers=self.headers)
        self.assertEqual(response.status,expected,await response.text())
        return response

    async def test_inline_thermostat_steps_and_access(self):
        from server import digest, now
        attrs={"supported_features":1,"temperature":20.5,"current_temperature":19.2,
               "min_temp":5,"max_temp":30,"target_temp_step":0.1}
        entity="climate.bathroom"
        async def states():
            return [{"entity_id":entity,"state":"heat","attributes":attrs}]
        self.ha.states=states
        for kind,target in [("expose","*"),("group","Residents")]:
            await self.post(self.admin,"rule",dict(entity=entity,kind=kind,target=target,actions=["view","setpoint"]))
        self.db.execute("INSERT INTO users(name,grp) VALUES('Andy','Residents')")
        self.db.execute("INSERT INTO devices VALUES(?,?,?,?,?,?)",("phone","Phone","Andy",digest("session"),1,now()+1000))
        self.headers["Cookie"]=COOKIE+"=session"
        async def thermostat():
            rows=await (await self.post(self.public,"home",{})).json()
            return rows[0]
        row=await thermostat()
        self.assertEqual((row["target"],row["measured"],row["increment"]),(20.5,19.2,0.5))
        await self.post(self.public,"act",dict(entity=entity,action="setpoint",value=21))
        self.assertEqual(self.ha.calls, [("climate","set_temperature",{"entity_id":entity,"temperature":21})])
        attrs["target_temp_step"]=1
        self.assertEqual((await thermostat())["increment"],1)
        for invalid in [True,21.5,31]:
            await self.post(self.public,"act",dict(entity=entity,action="setpoint",value=invalid),400)
        attrs["supported_features"]=2
        self.assertNotIn("setpoint",(await thermostat())["actions"])
        attrs["supported_features"]=1
        await self.post(self.admin,"rule",dict(entity=entity,kind="device",target="phone",actions=["view"]))
        await self.post(self.public,"act",dict(entity=entity,action="setpoint",value=20),403)

    async def test_curtain_controls_respect_capabilities_position_and_grants(self):
        from server import digest, now
        async def states():
            return [{"entity_id":"cover.curtains", "state":"open", "attributes":{
                "supported_features":7, "current_position":38, "device_class":"curtain"}}]
        self.ha.states=states
        entity="cover.curtains"
        for kind,target in [("expose","*"), ("group","Residents")]:
            await self.post(self.admin,"rule",dict(entity=entity,kind=kind,target=target,
                            actions=["open","stop","close","position","view"]))
        self.db.execute("INSERT INTO users(name,grp) VALUES('Andy','Residents')")
        self.db.execute("INSERT INTO devices VALUES(?,?,?,?,?,?)",("phone","Phone","Andy",digest("session"),1,now()+1000))
        self.headers["Cookie"]=COOKIE+"=session"
        rows=await (await self.post(self.public,"home",{})).json()
        self.assertEqual(rows[0]["position"],38)
        self.assertNotIn("stop",rows[0]["actions"])
        await self.post(self.public,"act",dict(entity=entity,action="stop"),400)
        await self.post(self.public,"act",dict(entity=entity,action="position",value=101),400)
        await self.post(self.public,"act",dict(entity=entity,action="position",value=65))
        self.assertEqual(self.ha.calls, [("cover","set_cover_position",{"entity_id":entity,"position":65})])
        await self.post(self.admin,"rule",dict(entity=entity,kind="device",target="phone",actions=["view"]))
        await self.post(self.public,"act",dict(entity=entity,action="open"),403)

    async def test_full_import_upgrades_lights_and_includes_curtains(self):
        async def dashboards():
            return {"light.group":{"view"}}, {"light.group":"Lights"}, 0
        async def states():
            return [{"entity_id":"light.group","attributes":{"entity_id":["light.rgb"]}},
                    {"entity_id":"light.rgb","attributes":{"supported_color_modes":["rgb"]}},
                    {"entity_id":"cover.window","attributes":{"device_class":"curtain","supported_features":15}},
                    {"entity_id":"cover.garage","attributes":{"device_class":"garage","supported_features":15}}]
        self.ha.dashboard_controls=dashboards
        self.ha.dashboard_states=states
        for kind,target,actions in [("expose","*",["view"]),("group","Residents",["view"]),("group","Guests",["view","color"])]:
            await self.post(self.admin,"rule",dict(entity="light.rgb",kind=kind,target=target,actions=actions))
        self.db.execute("INSERT INTO rules VALUES('light.rgb','device','panel','[]')")
        for expected in [2,0]:
            result=await (await self.post(self.admin,"enable-dashboard-controls",{"group":"Residents"})).json()
            self.assertEqual(result["added"],expected)
        from server import permissions
        self.assertIn("color",permissions(self.db,"light.rgb","Residents","phone"))
        self.assertEqual(permissions(self.db,"light.rgb","Guests","phone"),{"view"})
        self.assertEqual(permissions(self.db,"light.rgb","Residents","panel"),set())
        self.assertIn("position",permissions(self.db,"cover.window","Residents","phone"))
        self.assertFalse(permissions(self.db,"cover.garage","Residents","phone"))
        await self.post(self.public,"enable-dashboard-controls",{"group":"Residents"},401)

    async def test_dashboard_import_preserves_existing_restrictions(self):
        async def dashboards():
            return ({"light.test": {"view", "on"}, "sensor.private": {"view"}},
                    {"light.test": "Living room", "sensor.private": "Energy"}, 0)
        self.ha.dashboard_controls = dashboards
        await self.post(self.admin, "rule", dict(entity="sensor.private", kind="expose", target="*", actions=[]))
        for expected in [1, 0]:
            result = await self.post(self.admin, "import-dashboards", {"group": "Residents"})
            self.assertEqual((await result.json())["added"], expected)
        self.assertEqual(self.db.execute("SELECT page FROM pages WHERE entity='light.test'").fetchone()[0], "Living room")
        self.assertEqual(self.db.execute("SELECT count(*) FROM rules WHERE entity='sensor.private'").fetchone()[0], 1)
        await self.post(self.public, "import-dashboards", {"group": "Residents"}, 401)

    async def test_preview_and_saved_report(self):
        async def dashboards():
            return {"light.test": {"view", "dim"}}, {"light.test": "Living room"}, 1
        self.ha.dashboard_controls = dashboards
        await self.post(self.admin, "import-dashboards", {"group": "Residents"})
        config = await (await self.post(self.admin, "config", {})).json()
        entry, = config["reports"]["Residents"]["entries"]
        self.assertEqual(entry, {"entity":"light.test","page":"Living room","actions":["dim","view"],"added":True})
        rows = await (await self.post(self.admin, "preview", {"group":"Residents"})).json()
        self.assertEqual(rows[0]["room"], "Living room")
        self.assertEqual([(r["name"], r["page"], r["actions"]) for r in rows],
                         [("Test light", "Living room", ["dim", "view"])])
        self.assertEqual(await (await self.post(self.admin, "preview", {"group":"Guests"})).json(), [])
        await self.post(self.public, "preview", {"group":"Residents"}, 401)
        self.assertEqual(self.ha.calls, [])

    async def test_saved_design_reaches_only_its_group_and_platform(self):
        profile = {"group":"Residents","platform":"kobo"}
        design = {"title":"Wall panel","start":"Lights","theme":"paper","layout":"grid"}
        await self.post(self.admin,"save-design",dict(**profile,design=design))
        self.assertEqual(await (await self.post(self.admin,"design",profile)).json(),design)
        for group, platform in [("Guests","kobo"), ("Residents","android")]:
            result=await (await self.post(self.admin,"design",dict(group=group,platform=platform))).json()
            self.assertEqual(result["title"],"My home")
        await self.post(self.admin,"save-design",dict(**profile,design=dict(design,theme="unknown")),400)
        await self.post(self.public,"dashboard",{"platform":"kobo"},401)
        self.db.execute("INSERT INTO users(name,grp) VALUES('Andy','Residents')")
        from server import digest, now
        self.db.execute("INSERT INTO devices VALUES(?,?,?,?,?,?)",("panel","Kobo","Andy",digest("session"),1,now()+1000))
        self.headers["Cookie"]=COOKIE+"=session"
        result=await (await self.post(self.public,"dashboard",{"platform":"kobo","group":"Guests"})).json()
        self.assertEqual(result,{"rows":[],"design":dict(design,start="")})
        await self.post(self.public,"save-design",dict(**profile,design=design),404)

    async def test_complete_access_lifecycle(self):
        async def admin(op,**body):
            r=await self.post(self.admin,op,body)
            return await r.json()
        async def rule(kind,target,actions):
            return await admin("rule",entity="light.test",kind=kind,target=target,actions=actions)
        async def home():
            return await (await self.post(self.public,"home",{})).json()
        invite=await admin("invite",user="Andy",group="Residents")
        creds=dict(user="Andy",device="S24",password="test phrase only 123456")
        await self.post(self.public,"login",dict(**creds,invite="wrong"),401)
        r=await self.post(self.public,"login",dict(**creds,invite=invite["code"]))
        device=(await r.json())["device"]
        self.headers["Cookie"]=COOKIE+"="+r.cookies[COOKIE].value
        self.assertTrue(r.cookies[COOKIE]["secure"] and r.cookies[COOKIE]["httponly"])
        await self.post(self.public,"home",{},403)
        await self.post(self.public,"approve",{"device":device},403)
        await admin("approve",device=device)
        self.assertEqual(await home(),[])
        await rule("expose","*",["view","on","dim"])
        self.assertEqual(await home(),[])
        await rule("group","Residents",["view","on","dim","off"])
        self.assertEqual((await home())[0]["actions"],["dim","on","view"])
        await rule("device",device,["view","off"])
        self.assertEqual([x["entity"] for x in await home()],["light.test"])
        for action in ("on","off","dim"):
            await self.post(self.public,"act",dict(entity="light.test",action=action,value=42),403)
        await rule("device",device,[])
        self.assertEqual(await home(),[])
        await rule("device",device,None)
        await self.post(self.public,"act",dict(entity="light.test",action="dim",value=101),400)
        await self.post(self.public,"act",dict(entity="light.test",action="dim",value=42))
        self.assertEqual(self.ha.calls,[("light","turn_on",{"entity_id":"light.test","brightness_pct":42})])
        await self.post(self.public,"act",dict(entity="light.test",action="color",value="#aa8811"),403)
        for kind, target in [("expose","*"), ("group","Residents")]:
            await rule(kind,target,["view","color","temperature"])
        await self.post(self.public,"act",dict(entity="light.test",action="color",value="#aa8811"))
        self.assertEqual(self.ha.calls[-1][2]["rgb_color"], [170,136,17])
        await self.post(self.public,"act",dict(entity="light.test",action="color",value="orange"),400)
        await self.post(self.public,"act",dict(entity="light.test",action="temperature",value=2700))
        self.assertEqual(self.ha.calls[-1][2]["color_temp_kelvin"], 2700)
        await self.post(self.public,"act",dict(entity="light.test",action="temperature",value=8000),400)
        await rule("expose","*",[])
        self.assertEqual(await home(),[])
        await admin("revoke",device=device)
        await self.post(self.public,"home",{},401)

    async def test_ingress_admin_without_configured_password(self):
        client=TestClient(TestServer(routes(self.db,self.ha,"",True,"127.0.0.1")))
        await client.start_server()
        try:
            for user,expected in [("",403),("b"*32,403),("a"*32,200)]:
                self.headers["X-Remote-User-Id"]=user
                await self.post(client,"config",{},expected)
            await self.post(self.public,"config",{},401)
        finally:
            await client.close()

    async def test_management_boundary(self):
        await self.post(self.public,"config",{},401)
        r=await self.admin.post("/api/config",json={},headers={"X-Resident-Access":"1"})
        self.assertEqual(r.status,403)
        r=await self.public.post("/api/login",json={})
        self.assertEqual(r.status,403)


class UpgradeTest(unittest.TestCase):
    def test_existing_rules_and_group_identities(self):
        import tempfile
        from server import permissions
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "old.sqlite"
            db = database(path)
            with db:
                db.execute("PRAGMA user_version=0")
                db.execute("INSERT INTO groups VALUES ('Bewoners')")
                db.execute("INSERT INTO pages VALUES ('light.test','Lichten')")
                for kind, target, actions in [
                    ('expose', '*', '["bekijken","aan"]'),
                    ('group', 'Bewoners', '["bekijken","aan"]'),
                    ('device', 'phone', '["bekijken"]'),
                ]:
                    db.execute("INSERT INTO rules VALUES ('light.test',?,?,?)", (kind,target,actions))
            db.close()
            for _ in range(2):
                db = database(path)
                self.assertEqual(permissions(db,'light.test','Bewoners','phone'), {'view'})
                self.assertEqual(permissions(db,'light.test','Residents','phone'), set())
                self.assertEqual(db.execute("SELECT page FROM pages").fetchone()[0], 'Lights')
                db.close()

if __name__=="__main__":
    unittest.main()
