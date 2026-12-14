import json
import os

from config import settings

STATE_FILE = "bot_settings.json"

EDITABLE = {
    "AUTO_X": "Auto-translate X/Twitter links",
    "AUTO_TELEGRAM": "Auto-translate Telegram links",
    "AUTO_INSTAGRAM": "Auto-translate Instagram links",
    "TRANSLATE_IMAGES": "Image text translation (currently has no effect)",
    "DOWNLOAD_MEDIA": "Attach post media to replies",
}

MODULES = {
    "SUGGESTIONS": "Suggestions (/suggest)",
    "TICKETS": "Tickets (panel and new tickets)",
}

ALWAYS_ON = {"settings", "botstatus", "say", "suggest", "panel"}

MODULE_COMMANDS = {
    "suggest": "SUGGESTIONS",
    "panel": "TICKETS",
}

ACTIVITY_TYPES = ("playing", "watching", "listening", "competing", "custom")
STATUS_TYPES = ("online", "idle", "dnd", "invisible")

_state = {
    "enabled": True,
    "overrides": {},
    "modules": {},
    "presence": {"activity": None, "text": None, "status": "online"},
}


def load():
    if not os.path.exists(STATE_FILE):
        return

    try:
        with open(STATE_FILE, "r") as f:
            data = json.load(f)
    except Exception as e:
        print(f"Failed to load bot settings: {e}", flush=True)
        return

    _state["enabled"] = bool(data.get("enabled", True))

    for key, value in (data.get("overrides") or {}).items():
        if key in EDITABLE and isinstance(value, bool):
            _state["overrides"][key] = value
            setattr(settings, key, value)

    for key, value in (data.get("modules") or {}).items():
        if key in MODULES and isinstance(value, bool):
            _state["modules"][key] = value

    presence = data.get("presence") or {}
    activity = presence.get("activity")
    status = presence.get("status")

    _state["presence"] = {
        "activity": activity if activity in ACTIVITY_TYPES else None,
        "text": presence.get("text") if activity in ACTIVITY_TYPES else None,
        "status": status if status in STATUS_TYPES else "online",
    }


def save():
    try:
        with open(STATE_FILE, "w") as f:
            json.dump(_state, f, indent=4)
    except Exception as e:
        print(f"Failed to save bot settings: {e}", flush=True)


def is_enabled():
    return _state["enabled"]


def set_enabled(value):
    _state["enabled"] = bool(value)
    save()


def module_enabled(name):
    return _state["modules"].get(name, True)


def get_value(key):
    if key in MODULES:
        return module_enabled(key)

    return bool(getattr(settings, key, False))


def set_value(key, value):
    if key in MODULES:
        _state["modules"][key] = bool(value)
        save()
        return

    if key not in EDITABLE:
        raise KeyError(key)

    setattr(settings, key, bool(value))
    _state["overrides"][key] = bool(value)
    save()


def get_presence():
    return dict(_state["presence"])


def set_presence(activity, text, status):
    _state["presence"] = {"activity": activity, "text": text, "status": status}
    save()
