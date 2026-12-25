import sys
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"host"))
from light_groups import mirror_members
from server import database, dashboard_rows


class LightGroupsTest(unittest.TestCase):
    def test_paired_automations_and_visibility(self):
        def config(direction,members):
            return {"triggers":[{"trigger":"light.turned_"+direction, "target":{"entity_id":"light.group"}}],
                    "actions":[{"parallel":[{"if":"condition","then":[{"action":"light.turn_"+direction,"target":{"entity_id":members}}]}]}]}
        mirrors=mirror_members([config("on",["light.color","light.hidden","light.unrelated"]),
                                config("off",["light.color","light.hidden"])])
        self.assertEqual(mirrors,{"light.group":["light.color","light.hidden"]})
        states=[{"entity_id":"light."+name,"state":"on","attributes":{"supported_color_modes":modes,"min_color_temp_kelvin":2200,"max_color_temp_kelvin":6000}}
                for name,modes in [("group",["brightness"]),("color",["hs","color_temp"]),("white",["color_temp"]),("hidden",["onoff"])]]
        states[0]["mirror_members"]=mirrors["light.group"]
        db=database(":memory:")
        for s in states[:-1]:
            for kind,target in [("expose","*"),("group","Residents")]:
                db.execute("INSERT INTO rules VALUES(?,?,?,?)",(s["entity_id"],kind,target,'["view","dim","color","temperature"]'))
        group,color,white=dashboard_rows(db,states,"Residents")
        self.assertEqual(group["members"],["light.color"])
        self.assertEqual(group["actions"],["dim","view"])
        self.assertEqual(color["actions"],["color","dim","temperature","view"])
        self.assertEqual(white["actions"],["dim","temperature","view"])
        db.close()
