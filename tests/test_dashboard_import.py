import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "host"))
from dashboard_import import collect
from server import supported_actions


class DashboardImportTest(unittest.TestCase):
    def test_supported_light_modes(self):
        for mode, extras in [("onoff", []), ("brightness", ["dim"]), ("rgbww", ["dim", "color"]),
                             ("color_temp", ["dim", "temperature"])]:
            attrs = {"supported_color_modes": [mode], "min_color_temp_kelvin": 2000, "max_color_temp_kelvin": 6000}
            actions = supported_actions({"entity_id": "light.desk", "attributes": attrs})
            found = {}
            collect({"type": "light", "entity": "light.desk"}, {"light.desk": actions}, found)
            self.assertEqual(found["light.desk"], {"view", "on", "off", *extras})

    def test_only_visible_entities_and_supported_controls(self):
        found = {}
        config = {"views": [
            {"sections": [{"cards": [
                {"type": "entities", "entities": ["switch.lamp", "sensor.energy"]},
                {"type": "button", "entity": "light.desk", "tap_action": {"action": "toggle"}},
                {"type": "conditional", "card": {"entity": "sensor.hidden"}},
                {"entity": "switch.unknown"},
                {"type": "button", "tap_action": {"action": "perform-action",
                   "perform_action": "light.turn_on", "target": {"entity_id": "light.hidden"},
                   "data": {"brightness_pct": 5}}}
            ]}]},
            {"visible": [{"user": "owner"}], "cards": [{"entity": "sensor.hidden"}]}
        ]}
        known = {"switch.lamp", "sensor.energy", "light.desk", "sensor.hidden", "light.hidden"}
        self.assertEqual(collect(config, known, found), 2)
        self.assertEqual(found, {"switch.lamp": {"on", "off", "view"},
                                 "sensor.energy": {"view"}, "light.desk": {"on", "off", "view"}})
