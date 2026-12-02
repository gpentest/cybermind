"""Écoute D-Bus du verrouillage/déverrouillage (GNOME + logind), via jeepney.

* bus de session : ``org.gnome.ScreenSaver.ActiveChanged(b)`` ;
* bus système   : signaux ``Lock``/``Unlock`` et propriété ``LockedHint`` de la
  session graphique de l'utilisateur (``org.freedesktop.login1``).

Chaque source tourne dans un thread démon ; les transitions passent par
``LockStateMachine`` puis sont remises au rappel ``on_transition``.
Si D-Bus est indisponible, l'application reste utilisable (journalisé).
"""
from __future__ import annotations

import logging
import os
import threading
from typing import Callable

from cybermind.ubuntu.lock_state import LockStateMachine, Transition

log = logging.getLogger(__name__)


class SessionMonitor:
    def __init__(self, on_transition: Callable[[Transition], None]) -> None:
        self._callback = on_transition
        self._machine = LockStateMachine()
        self._mutex = threading.Lock()
        self._stop = threading.Event()
        self._threads: list[threading.Thread] = []

    # Appelé depuis les threads d'écoute (et par les tests).
    def report(self, locked: bool, source: str) -> None:
        with self._mutex:
            transition = self._machine.feed(locked, source)
        log.debug("Signal verrouillage=%s source=%s → %s", locked, source, transition)
        if transition:
            self._callback(transition)

    def start(self) -> None:
        for target, name in ((self._run_gnome, "gnome-screensaver"), (self._run_logind, "logind")):
            t = threading.Thread(target=self._guard, args=(target, name), name=f"cm-{name}", daemon=True)
            t.start()
            self._threads.append(t)

    def stop(self) -> None:
        self._stop.set()

    def _guard(self, target: Callable[[], None], name: str) -> None:
        try:
            target()
        except Exception as exc:  # D-Bus absent, service non fourni par l'environnement, etc.
            log.warning("Source %s indisponible : %s", name, exc)

    def _loop(self, conn, rule, handle) -> None:
        from jeepney.bus_messages import message_bus
        conn.send_and_get_reply(message_bus.AddMatch(rule))
        with conn.filter(rule) as queue:
            while not self._stop.is_set():
                try:
                    msg = conn.recv_until_filtered(queue, timeout=1.0)
                except TimeoutError:
                    continue
                handle(msg)

    def _run_gnome(self) -> None:
        from jeepney import MatchRule
        from jeepney.io.blocking import open_dbus_connection
        conn = open_dbus_connection(bus="SESSION")
        rule = MatchRule(type="signal", interface="org.gnome.ScreenSaver", member="ActiveChanged",
                         path="/org/gnome/ScreenSaver")
        log.info("Écoute de org.gnome.ScreenSaver active")
        try:
            self._loop(conn, rule, lambda m: self.report(bool(m.body[0]), "gnome"))
        finally:
            conn.close()

    def _run_logind(self) -> None:
        from jeepney import DBusAddress, MatchRule, Properties
        from jeepney.io.blocking import open_dbus_connection
        conn = open_dbus_connection(bus="SYSTEM")
        try:
            user = DBusAddress(f"/org/freedesktop/login1/user/_{os.getuid()}", bus_name="org.freedesktop.login1",
                               interface="org.freedesktop.login1.User")
            reply = conn.send_and_get_reply(Properties(user).get("Display"))
            _sig, (sid, spath) = reply.body[0]
            if not spath or spath == "/":
                raise RuntimeError("aucune session graphique logind")
            rule = MatchRule(type="signal", sender="org.freedesktop.login1", path=spath)
            log.info("Écoute de la session logind %s", sid)

            def handle(msg) -> None:
                member = msg.header.fields.get(3)  # HeaderFields.member
                if member == "Lock":
                    self.report(True, "logind")
                elif member == "Unlock":
                    self.report(False, "logind")
                elif member == "PropertiesChanged":
                    changed = msg.body[1]
                    if "LockedHint" in changed:
                        self.report(bool(changed["LockedHint"][1]), "logind-hint")

            self._loop(conn, rule, handle)
        finally:
            conn.close()
