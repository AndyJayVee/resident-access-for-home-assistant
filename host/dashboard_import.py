"""Read explicit dashboard entities and supported controls without executing cards."""

TOGGLE = {"light": ("on", "off"), "switch": ("on", "off"),
          "automation": ("enable", "disable")}


def collect(config, known, found):
    skipped = 0

    def add(entity, actions=()):
        if isinstance(entity, str) and entity in known:
            found.setdefault(entity, {"view"}).update(actions)

    def add_control(entity):
        domain = entity.partition(".")[0]
        if domain in ("light", "cover", "climate") and entity in known:
            add(entity, known[entity])
        else:
            add(entity, TOGGLE.get(domain, ()))

    def visit(card, row=False):
        nonlocal skipped
        if isinstance(card, str):
            if row:
                add_control(card)
            return
        if not isinstance(card, dict):
            return
        if card.get("subview") or card.get("type") == "conditional" or any(key in card for key in ("visibility", "visible", "conditions", "confirmation")):
            skipped += 1
            return
        entity = card.get("entity")
        domain = entity.partition(".")[0] if isinstance(entity, str) else ""
        add(entity)
        if row and isinstance(entity, str) and not card.get("type") and not any(k in card for k in ("tap_action", "hold_action", "double_tap_action")):
            add_control(entity)
        if ((card.get("type") in ("light", "tile") and domain == "light") or (card.get("type") in ("tile","thermostat") and domain == "climate") or (card.get("type") == "tile" and domain == "cover")) and not any(
                k in card for k in ("tap_action", "hold_action", "double_tap_action")):
            add_control(entity)
        for key in ("tap_action", "hold_action", "double_tap_action"):
            action = card.get(key)
            if not isinstance(action, dict) or "confirmation" in action:
                continue
            if action.get("action") == "toggle":
                add(entity, TOGGLE.get(domain, ()))
            if action.get("action") in ("call-service", "perform-action"):
                service = action.get("perform_action", action.get("service"))
                target = action.get("target", {})
                data = action.get("data", action.get("service_data", {}))
                if not isinstance(target, dict) or not isinstance(data, dict):
                    continue
                if (set(target) | set(data)) - {"entity_id"} or (target and data):
                    continue
                ids = (target or data).get("entity_id", [])
                for item in ids if isinstance(ids, list) else [ids]:
                    if not isinstance(item, str):
                        continue
                    d = item.partition(".")[0]
                    if d in TOGGLE and service in (d+".turn_on", d+".turn_off", d+".toggle"):
                        on, off = TOGGLE[d]
                        add(item, (on, off) if service.endswith(".toggle") else
                            (on,) if service.endswith(".turn_on") else (off,))
                    elif d == "script" and service == "script.turn_on":
                        add(item, ("run",))
                if isinstance(service, str) and service.startswith("script.") and not target and not data:
                    add(service, ("run",))
        for key in ("views", "sections", "cards", "badges", "elements", "entities", "chips"):
            children = card.get(key)
            if isinstance(children, list):
                for child in children:
                    if key == "badges" and isinstance(child, str):
                        add(child)
                    else:
                        visit(child, row=key == "entities" and card.get("type") == "entities")
        if "card" in card:
            visit(card["card"])

    visit(config)
    return skipped
