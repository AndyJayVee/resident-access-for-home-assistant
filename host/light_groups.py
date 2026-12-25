"""Recognize paired light mirroring automations without executing their templates."""
import re

LIGHT = re.compile(r"light\.[a-z0-9_]+")


def mirror_members(configs):
    pairs = {}
    for config in configs:
        triggers = config.get("triggers", config.get("trigger", []))
        if not isinstance(triggers, list):
            triggers = [triggers]
        for trigger in triggers:
            if not isinstance(trigger, dict):
                continue
            kind = trigger.get("trigger", trigger.get("platform"))
            direction = {"light.turned_on":"turn_on", "light.turned_off":"turn_off"}.get(kind)
            target = trigger.get("target", {})
            parent = target.get("entity_id") if isinstance(target, dict) else None
            if direction is None or not isinstance(parent, str) or not LIGHT.fullmatch(parent):
                continue
            members = pairs.setdefault(parent, {}).setdefault(direction, [])
            def visit(node):
                if isinstance(node, list):
                    for child in node:
                        visit(child)
                elif isinstance(node, dict):
                    if node.get("action", node.get("service")) == "light."+direction:
                        target = node.get("target", {})
                        ids = target.get("entity_id", []) if isinstance(target, dict) else []
                        for item in ids if isinstance(ids,list) else [ids]:
                            if isinstance(item,str) and LIGHT.fullmatch(item) and item != parent and item not in members:
                                members.append(item)
                    for key in ("parallel","sequence","then"):
                        visit(node.get(key))
            visit(config.get("actions", config.get("action")))
    return {parent:[m for m in actions.get("turn_on", []) if m in actions.get("turn_off", [])]
            for parent, actions in pairs.items()}
