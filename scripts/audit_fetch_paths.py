import os
import re
import sys
from pathlib import Path


TEMPLATE_ROOT = Path(__file__).resolve().parents[1] / "app" / "templates"

FETCH_RE = re.compile(r"fetch\(\s*([`'])(/[^`']+)\1")


def iter_template_files():
    for path in TEMPLATE_ROOT.rglob("*.html"):
        yield path


def normalize_prefix(path: str) -> str:
    # For template literals, keep only the prefix before ${...}
    if "${" in path:
        path = path.split("${", 1)[0]
    # For Jinja templates, keep only the prefix before {{ ... }}
    if "{{" in path:
        path = path.split("{{", 1)[0]
    return path


def main():
    from app import create_app

    app = create_app("testing")
    rules = [str(r.rule) for r in app.url_map.iter_rules()]

    prefixes: dict[str, list[str]] = {}
    for path in iter_template_files():
        text = path.read_text(encoding="utf-8", errors="ignore")
        for _, raw in FETCH_RE.findall(text):
            prefix = normalize_prefix(raw)
            prefixes.setdefault(prefix, []).append(str(path.relative_to(TEMPLATE_ROOT)))

    missing = []
    for prefix, locations in sorted(prefixes.items()):
        if prefix == "/":
            continue
        if not any(r.startswith(prefix) for r in rules):
            missing.append((prefix, locations))

    print(f"Fetch prefixes: {len(prefixes)}")
    print(f"Missing prefixes: {len(missing)}")
    if missing:
        for prefix, locations in missing:
            loc = ", ".join(locations[:5])
            more = "" if len(locations) <= 5 else f" (+{len(locations) - 5} more)"
            print(f"- {prefix}: {loc}{more}")
        raise SystemExit(1)

    print("OK")


if __name__ == "__main__":
    repo_root = Path(__file__).resolve().parents[1]
    os.chdir(repo_root)
    sys.path.insert(0, str(repo_root))
    main()
