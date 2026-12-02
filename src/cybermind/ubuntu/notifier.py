"""Notifications natives (org.freedesktop.Notifications) — contenu générique, jamais la question."""
from __future__ import annotations

import logging

log = logging.getLogger(__name__)


def notify(title: str, body: str, icon: str = "cybermind", timeout_ms: int = 8000) -> bool:
    try:
        from jeepney import DBusAddress, new_method_call
        from jeepney.io.blocking import open_dbus_connection
        addr = DBusAddress("/org/freedesktop/Notifications", bus_name="org.freedesktop.Notifications",
                           interface="org.freedesktop.Notifications")
        msg = new_method_call(addr, "Notify", "susssasa{sv}i",
                              ("CyberMind", 0, icon, title, body, [], {}, timeout_ms))
        with open_dbus_connection(bus="SESSION") as conn:
            conn.send_and_get_reply(msg, timeout=3)
        return True
    except Exception as exc:
        log.debug("Notification impossible : %s", exc)
        return False
