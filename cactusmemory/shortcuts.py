"""Passive shortcut registrations. Never install a global keyboard listener."""

import os
import sys

from PySide6.QtCore import QObject, QSocketNotifier, Signal


def parse(sequence):
    parts = sequence.split("+")
    key = parts.pop()
    if (
        not parts
        or not set(parts) <= {"Ctrl", "Alt", "Shift", "Meta"}
        or key not in [*"ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789", "Space"]
    ):
        raise ValueError("Choose a modified letter, digit or space")
    return parts, key


class X11:
    def __init__(self, sequence, activate):
        from Xlib import XK, X, display

        mods, key = parse(sequence)
        self.display = d = display.Display()
        root = d.screen().root
        code = d.keysym_to_keycode(XK.string_to_keysym(key.lower()))
        mask = sum(
            {
                "Ctrl": X.ControlMask,
                "Alt": X.Mod1Mask,
                "Shift": X.ShiftMask,
                "Meta": X.Mod4Mask,
            }[m]
            for m in mods
        )
        errors = []

        def failed(err, *args):
            errors.append(err)
            return 1

        if code:
            for lock in [0, X.LockMask, X.Mod2Mask, X.LockMask | X.Mod2Mask]:
                root.grab_key(
                    code,
                    mask | lock,
                    False,
                    X.GrabModeAsync,
                    X.GrabModeAsync,
                    onerror=failed,
                )
            d.sync()
        if errors or not code:
            d.close()
            raise ValueError("Already assigned")
        self.notify = QSocketNotifier(d.fileno(), QSocketNotifier.Read)

        def drain(*args):
            while d.pending_events():
                if d.next_event().type == X.KeyPress:
                    activate()

        self.notify.activated.connect(drain)
        self.drain = drain

    def close(self):
        self.notify.setEnabled(False)
        self.display.close()


class Carbon:
    def __init__(self, sequence, activate):
        import ctypes as c

        mods, key = parse(sequence)
        codes = dict(
            zip(
                "ASDFH GZXCV BQWERYT123465=97-80]OU[IP LJK '  ,/NM.".replace(" ", ""),
                [
                    0,
                    1,
                    2,
                    3,
                    4,
                    5,
                    6,
                    7,
                    8,
                    9,
                    11,
                    12,
                    13,
                    14,
                    15,
                    16,
                    17,
                    18,
                    19,
                    20,
                    21,
                    22,
                    23,
                    24,
                    25,
                    26,
                    27,
                    28,
                    29,
                    30,
                    31,
                    32,
                    33,
                    34,
                    35,
                    37,
                    38,
                    40,
                    39,
                    43,
                    44,
                    45,
                    46,
                    47,
                ],
            )
        )
        codes["Space"] = 49
        # Qt portable Ctrl is Command on macOS. Meta maps to physical Control.
        flags = sum(
            {"Ctrl": 256, "Shift": 512, "Alt": 2048, "Meta": 4096}[m] for m in mods
        )
        api = self.api = c.CDLL("/System/Library/Frameworks/Carbon.framework/Carbon")
        api.GetApplicationEventTarget.restype = c.c_void_p
        target = c.c_void_p(api.GetApplicationEventTarget())
        fourcc = int.from_bytes(b"keyb", "big")
        pair = c.c_uint32 * 2

        class ID(c.Structure):
            _fields_ = [("signature", c.c_uint32), ("id", c.c_uint32)]

        self.handler = c.c_void_p()
        self.ref = c.c_void_p()
        callback = c.CFUNCTYPE(c.c_int, c.c_void_p, c.c_void_p, c.c_void_p)
        self.callback = callback(lambda *_: activate() or 0)
        if api.RegisterEventHotKey(
            codes[key],
            flags,
            ID(0x43414354, id(self) & 0xFFFFFFFF),
            target,
            0,
            c.byref(self.ref),
        ):
            raise ValueError("Already assigned")
        if api.InstallEventHandler(
            target, self.callback, 1, pair(fourcc, 5), None, c.byref(self.handler)
        ):
            api.UnregisterEventHotKey(self.ref)
            raise ValueError("Registration denied")

    def close(self):
        self.api.UnregisterEventHotKey(self.ref)
        self.api.RemoveEventHandler(self.handler)


def backend():
    if sys.platform == "darwin":
        return Carbon
    if os.getenv("XDG_SESSION_TYPE") == "wayland" or os.getenv("WAYLAND_DISPLAY"):
        from .portal import Portal

        return Portal
    return X11


class Shortcuts(QObject):
    show = Signal()
    message = Signal(str)
    resolved = Signal(object, bool)

    def __init__(self, engine):
        super().__init__()
        self.engine = engine
        self.binding = self.candidate = None
        self.resolved.connect(self.finish)
        self.error = ""

    def set(self, sequence):
        if self.candidate:
            self.candidate.close()
            self.candidate = None
        if self.binding and self.engine.config["shortcut"] == sequence:
            return
        if not sequence:
            self.close()
            self.engine.save(shortcut="")
            self.error = ""
            self.message.emit("Shortcut removed")
            return
        try:
            parse(sequence)
            self.candidate = backend()(sequence, self.show.emit)
            self.candidate.sequence = sequence
            if hasattr(self.candidate, "begin"):
                self.candidate.begin(self.resolved.emit)
            else:
                self.finish(self.candidate, True)
        except Exception:
            self.finish(self.candidate, False)

    def finish(self, binding, ok):
        if binding is not self.candidate:
            return
        self.candidate = None
        if ok:
            if self.binding:
                self.binding.close()
            self.binding = binding
            self.engine.save(shortcut=binding.sequence)
            self.error = ""
            self.message.emit("Shortcut active")
        else:
            if binding:
                binding.close()
            self.error = "Unavailable, in use or permission denied. Try another combination or assign cactusmemory --show in desktop settings."
            self.message.emit(self.error)

    def close(self):
        for b in [self.binding, self.candidate]:
            if b:
                b.close()
        self.binding = self.candidate = None
