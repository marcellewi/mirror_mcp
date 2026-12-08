"""Activate the labelled Chrome menu item inside the disposable test display."""
import os
import subprocess
import time

import pyatspi

TITLE = "Revisar selección en Mirror"


def find_menu(node, depth=0):
    if depth > 18:
        return None
    if node.name == TITLE and node.getRole() == pyatspi.ROLE_MENU_ITEM:
        return node
    for child in node:
        if child is None:
            continue
        result = find_menu(child, depth + 1)
        if result is not None:
            return result
    return None


def main():
    if os.environ.get("MIRROR_ISOLATED_DISPLAY") != "1":
        raise SystemExit("Usá run_native_linux.sh en un runner de prueba dedicado.")
    subprocess.run(["xdotool","key","Menu"],check=True,timeout=5)
    deadline = time.monotonic() + 12
    while time.monotonic() < deadline:
        for app in pyatspi.Registry.getDesktop(0):
            if not any(name in (app.name or "").lower() for name in ("chrome","chromium")):
                continue
            item = find_menu(app)
            if item is not None:
                action = item.queryAction()
                if action.nActions and action.doAction(0):
                    return
        time.sleep(.15)
    raise SystemExit("El navegador no expuso el ítem nativo de Mirror a AT-SPI.")


if __name__ == "__main__":
    main()
