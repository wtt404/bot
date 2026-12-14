import json
import os

from config import settings

STATE_FILE = "bot_settings.json"

EDITABLE = {
    "AUTO_X": "Automatic X translation and embeds",
    "AUTO_TELEGRAM": "Automatic Telegram translation and embeds",
    "AUTO_INSTAGRAM": "Automatic Instagram translation and embeds",
    "TRANSLATE_IMAGES": "Image text translation (no effect yet)",
    "DOWNLOAD_MEDIA": "Media downloads and attachments",
}

MODULES = {
    "SUGGESTIONS": "Suggestions system",
    "TICKETS": "Tickets system",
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
    "blacklist": {},
    "presence": {"activity": None, "text": None, "status": "online"},
}


_loaded = False
_registered = set()


def register(name):
    _registered.add(name)


def registered(name):
    return name in _registered


def is_loaded():
    return _loaded


def load():
    global _loaded

    _loaded = True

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

    for guild_id, channel_ids in (data.get("blacklist") or {}).items():
        if isinstance(channel_ids, list):
            _state["blacklist"][str(guild_id)] = [i for i in channel_ids if isinstance(i, int)]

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


def get_blacklist(guild_id):
    return list(_state["blacklist"].get(str(guild_id), []))


def set_blacklist(guild_id, channel_ids):
    unique = list(dict.fromkeys(int(i) for i in channel_ids))

    if unique:
        _state["blacklist"][str(guild_id)] = unique
    else:
        _state["blacklist"].pop(str(guild_id), None)

    save()


def is_blacklisted(channel):
    guild = getattr(channel, "guild", None)

    if guild is None:
        return False

    blocked = set(_state["blacklist"].get(str(guild.id), []))

    if not blocked:
        return False

    for candidate in (channel, getattr(channel, "parent", None)):
        if candidate is None:
            continue

        if candidate.id in blocked or getattr(candidate, "category_id", None) in blocked:
            return True

    return False


def get_presence():
    return dict(_state["presence"])


def set_presence(activity, text, status):
    _state["presence"] = {"activity": activity, "text": text, "status": status}
    save()
