"""Configure a single shared folder before Syncthing starts, preserving identity and peers."""
import argparse
import os
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path


def configure(path, require_auth=False):
    path = Path(path)
    tree = ET.parse(path)
    root = tree.getroot()
    if root.tag != "configuration":
        raise ValueError("Unexpected Syncthing configuration format")
    changed = False
    folders = root.findall("folder")
    matches = [folder for folder in folders if folder.get("id") == "activitywatch"]
    if len(matches) > 1:
        raise ValueError("Duplicate activitywatch folder IDs")
    if any(folder.get("id") != "activitywatch" and
           os.path.normpath(folder.get("path", "")) == "/sync" for folder in folders):
        raise ValueError("/sync is already configured with another folder ID")
    if matches:
        if matches[0].get("path") != "/sync":
            raise ValueError("Existing activitywatch folder points to a different path")
    else:
        folder = ET.Element("folder", id="activitywatch", label="ActivityWatchSync",
                            path="/sync", type="sendreceive", ignorePerms="true")
        root.insert(0, folder)
        changed = True
    if require_auth:
        gui = root.find("gui")
        if gui is None or not gui.findtext("user") or not gui.findtext("password"):
            raise ValueError("Syncthing GUI credentials were not configured")
        mode = gui.find("authMode")
        if mode is None:
            mode = ET.SubElement(gui, "authMode")
        if mode.text != "static":
            mode.text = "static"
            changed = True
    if changed:
        fd, temporary = tempfile.mkstemp(prefix=".config-", dir=path.parent)
        try:
            with os.fdopen(fd, "wb") as output:
                tree.write(output, encoding="utf-8", xml_declaration=True)
                output.flush()
                os.fsync(output.fileno())
            os.replace(temporary, path)
        finally:
            if os.path.exists(temporary):
                os.unlink(temporary)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("config")
    parser.add_argument("--require-auth", action="store_true")
    args = parser.parse_args()
    configure(args.config, args.require_auth)
