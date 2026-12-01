"""Check marketplace identity and validate the plugin sources in the Git catalog."""

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MARKETPLACE = "codex-plugin-marketplace"


def main() -> None:
    market = json.loads((ROOT / ".agents/plugins/marketplace.json").read_text())
    if market["name"] != MARKETPLACE:
        raise ValueError(f"Keep the marketplace subscription ID {MARKETPLACE}")
    seen = set()
    for plugin in market["plugins"]:
        name = plugin["name"]
        if name in seen or not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", name):
            raise ValueError(f"Duplicate or invalid plugin name: {name!r}")
        seen.add(name)
        source = plugin["source"]
        if source["source"] in {"local", "git-subdir"}:
            path = source["path"]
            if not path.startswith("./") or ".." in Path(path).parts or not path[2:]:
                raise ValueError(f"Use a relative path within the repository for {name}")
        if source["source"] == "local":
            root = (ROOT / source["path"]).resolve()
            if not root.is_relative_to(ROOT):
                raise ValueError(f"Plugin {name} resolved outside the repository")
            manifest = root / "plugin.json"
            if not manifest.exists():
                manifest = root / ".codex-plugin/plugin.json"
            if json.loads(manifest.read_text())["name"] != name:
                raise ValueError(f"The plugin manifest name must match {name}")
        elif source["source"] in {"url", "git-subdir"}:
            if not re.fullmatch(r"[0-9a-f]{40}", source["sha"]):
                raise ValueError(f"Pin {name} to a full Git commit SHA")
            if not source["url"].startswith("https://"):
                raise ValueError(f"Use a public HTTPS Git URL for {name}")
        else:
            raise ValueError(f"Unsupported source type for {name}")
        if not plugin["category"] or not all(plugin["policy"][key] for key in ("installation", "authentication")):
            raise ValueError(f"Add the category and installation/authentication policy for {name}")
    print(f"Validated {MARKETPLACE} with {len(seen)} plugin entries")


if __name__ == "__main__":
    main()
