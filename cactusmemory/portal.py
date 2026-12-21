"""Asynchronous xdg-desktop-portal GlobalShortcuts session, owned by its bus connection."""

import asyncio
import threading
import uuid

from dbus_next import Message, MessageType, Variant
from dbus_next.aio import MessageBus

from .shortcuts import parse

DEST = "org.freedesktop.portal.Desktop"
PATH = "/org/freedesktop/portal/desktop"
API = "org.freedesktop.portal.GlobalShortcuts"


class Portal:
    def __init__(self, sequence, activate):
        mods, key = parse(sequence)
        keys = {"Ctrl": "CTRL", "Shift": "SHIFT", "Meta": "LOGO", "Alt": "ALT"}
        self.trigger = "+".join([keys[m] for m in mods] + [key.lower()])
        self.activate = activate
        self.loop = asyncio.new_event_loop()
        self.thread = threading.Thread(target=self.run, daemon=True)
        self.task = None
        self.closed = False

    def begin(self, done):
        self.done = done
        self.thread.start()

    def run(self):
        asyncio.set_event_loop(self.loop)
        self.task = self.loop.create_task(self.register())
        try:
            self.loop.run_until_complete(self.task)
        except asyncio.CancelledError:
            pass
        except Exception:
            self.done(self, False)
        finally:
            self.loop.close()

    async def register(self):
        bus = await MessageBus().connect()
        session = None
        waiting = {}

        def signal(msg):
            if msg.message_type != MessageType.SIGNAL:
                return
            if msg.member == "Response" and msg.path in waiting:
                future = waiting.pop(msg.path)
                if not future.done():
                    future.set_result(msg.body)
            if (
                msg.interface == API
                and msg.member == "Activated"
                and msg.body[:2] == [session, "show"]
            ):
                self.activate()

        bus.add_message_handler(signal)

        async def request(method, signature, body, options):
            token = "cm" + uuid.uuid4().hex
            options["handle_token"] = Variant("s", token)
            sender = bus.unique_name[1:].replace(".", "_")
            path = f"{PATH}/request/{sender}/{token}"
            future = waiting[path] = self.loop.create_future()
            reply = await bus.call(
                Message(
                    destination=DEST,
                    path=PATH,
                    interface=API,
                    member=method,
                    signature=signature,
                    body=body + [options],
                )
            )
            if reply.message_type == MessageType.ERROR:
                raise RuntimeError
            status, result = await asyncio.wait_for(future, 120)
            if status:
                raise PermissionError
            return result

        try:
            await bus.call(
                Message(
                    destination="org.freedesktop.DBus",
                    path="/org/freedesktop/DBus",
                    interface="org.freedesktop.DBus",
                    member="AddMatch",
                    signature="s",
                    body=[f"type='signal',sender='{DEST}',path_namespace='{PATH}'"],
                )
            )
            result = await request(
                "CreateSession",
                "a{sv}",
                [],
                {"session_handle_token": Variant("s", "cm" + uuid.uuid4().hex)},
            )
            session = result["session_handle"].value
            shortcuts = [
                [
                    "show",
                    {
                        "description": Variant("s", "Show CactusMemory"),
                        "preferred_trigger": Variant("s", self.trigger),
                    },
                ]
            ]
            response = await request(
                "BindShortcuts", "oa(sa{sv})sa{sv}", [session, shortcuts, ""], {}
            )
            if not any(entry[0] == "show" for entry in response["shortcuts"].value):
                raise PermissionError
            self.done(self, True)
            await asyncio.Future()
        finally:
            if session:
                await bus.send(
                    Message(
                        destination=DEST,
                        path=session,
                        interface="org.freedesktop.portal.Session",
                        member="Close",
                    )
                )
            bus.disconnect()

    def close(self):
        if self.thread.is_alive() and not self.loop.is_closed():
            self.loop.call_soon_threadsafe(lambda: self.task.cancel())
            self.thread.join(timeout=2)
