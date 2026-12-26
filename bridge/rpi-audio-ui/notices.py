# SPDX-License-Identifier: GPL-3.0-or-later
"""Brief, bounded connection notices (views.Toast). Baseline snapshots do not announce devices already plugged in."""

from collections import deque

import ui
from views import Toast

SHOW_S = 3.0


class Notifier:
    def __init__(self):
        self.previous, self.blocked = None, {}
        self.queue = deque(maxlen=8)
        self.current, self.until = None, 0.0
        self.changed = False

    def dismiss(self):
        self.current, self.until = None, 0.0
        self.queue.clear()

    def read(self, status, hardware, now):
        self.changed = False
        if "devices" in hardware:
            devices = {d.get("card") or d["identity"]: d for d in ui.inventory(status, hardware)}
            wifi = hardware.get("wifi", {}).get("state", "unknown")
            usb = hardware.get("usb_state", "unknown")
            snapshot = (devices, wifi, usb)
            if self.previous is not None:
                before, old_wifi, old_usb = self.previous
                for key in sorted(devices.keys() - before.keys()):
                    self.queue.append(Toast(ui.device_label(devices[key]), "Connected", "plug"))
                for key in sorted(before.keys() - devices.keys()):
                    self.queue.append(Toast(ui.device_label(before[key]), "Unplugged", "unplug"))
                if wifi != old_wifi and wifi != "unknown" and old_wifi != "unknown":
                    self.queue.append(Toast("WiFi", hardware["wifi"].get("name") or "Connected") if wifi == "up"
                                      else Toast("WiFi", "Disconnected", "unplug"))
                if usb != old_usb and usb != "unknown" and old_usb != "unknown":
                    if usb == "configured":
                        self.queue.append(Toast("USB host", "Connected", "plug"))
                    elif usb == "not attached":
                        self.queue.append(Toast("USB host", "Unplugged", "unplug"))
            self.previous = snapshot
        if status:
            blocked = {}
            for dev in status.get("devices", []):
                for side in ("in", "out"):
                    info = dev.get(side, {})
                    why = info.get("blocked")
                    if not why and not (status.get("standalone") or status.get("hub")) and info and \
                            info.get("start", 1) is None:
                        why = "no free channels"
                    if why:
                        blocked[(dev["identity"], side)] = why
                        if self.blocked.get((dev["identity"], side)) != why:
                            detail = "USB port full" if "budget" in why.lower() else \
                                "No free channels" if "channels" in why.lower() else "Cannot start"
                            self.queue.append(Toast(ui.device_label(dev), detail, "error"))
            self.blocked = blocked
        if now >= self.until:
            self.current = None
            if self.queue:
                self.current = self.queue.popleft()
                self.until, self.changed = now + SHOW_S, True
        return self.current
