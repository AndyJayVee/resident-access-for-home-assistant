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
        return [{"entity_id":"light.test","state":"off","attributes":{"friendly_name":"Testlamp"}},
                {"entity_id":"sensor.private","state":"secret","attributes":{}}]
    async def catalog(self):
        return [],{}
    async def call(self,domain,service,data):
        self.calls.append((domain,service,data))


class AccessTest(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.db=database(":memory:")
        self.ha=FakeHA()
        self.headers={"X-Mijn-Huis":"1","X-Beheer":"test-admin"}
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

    async def test_complete_access_lifecycle(self):
        async def admin(op,**body):
            r=await self.post(self.admin,op,body)
            return await r.json()
        async def rule(kind,target,actions):
            return await admin("rule",entity="light.test",kind=kind,target=target,actions=actions)
        async def home():
            return await (await self.post(self.public,"home",{})).json()
        invite=await admin("invite",user="Andy",group="Bewoners")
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
        await rule("expose","*",["bekijken","aan","dimmen"])
        self.assertEqual(await home(),[])
        await rule("group","Bewoners",["bekijken","aan","dimmen","uit"])
        self.assertEqual((await home())[0]["actions"],["aan","bekijken","dimmen"])
        await rule("device",device,["bekijken","uit"])
        self.assertEqual([x["entity"] for x in await home()],["light.test"])
        for action in ("aan","uit","dimmen"):
            await self.post(self.public,"act",dict(entity="light.test",action=action,value=42),403)
        await rule("device",device,[])
        self.assertEqual(await home(),[])
        await rule("device",device,None)
        await self.post(self.public,"act",dict(entity="light.test",action="dimmen",value=101),400)
        await self.post(self.public,"act",dict(entity="light.test",action="dimmen",value=42))
        self.assertEqual(self.ha.calls,[("light","turn_on",{"entity_id":"light.test","brightness_pct":42})])
        await rule("expose","*",[])
        self.assertEqual(await home(),[])
        await admin("revoke",device=device)
        await self.post(self.public,"home",{},401)

    async def test_management_boundary(self):
        await self.post(self.public,"config",{},401)
        r=await self.admin.post("/api/config",json={},headers={"X-Mijn-Huis":"1"})
        self.assertEqual(r.status,403)
        r=await self.public.post("/api/login",json={})
        self.assertEqual(r.status,403)

if __name__=="__main__":
    unittest.main()
