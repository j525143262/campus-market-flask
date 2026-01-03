import os
import re
import sys
from pathlib import Path


TEMPLATE_ROOT = Path(__file__).resolve().parents[1] / "app" / "templates"


URL_FOR_RE = re.compile(r"url_for\(\s*['\"]([^'\"]+)['\"]")


def iter_template_files():
    for path in TEMPLATE_ROOT.rglob("*.html"):
        yield path


def extract_url_for_endpoints(text: str) -> set[str]:
    return set(URL_FOR_RE.findall(text))


def main():
    from app import create_app

    app = create_app("testing")
    existing = set(app.view_functions.keys())
    existing.add("static")

    referenced: dict[str, list[str]] = {}
    for path in iter_template_files():
        text = path.read_text(encoding="utf-8", errors="ignore")
        for ep in sorted(extract_url_for_endpoints(text)):
            referenced.setdefault(ep, []).append(str(path.relative_to(TEMPLATE_ROOT)))

    missing = sorted([ep for ep in referenced.keys() if ep not in existing])

    print(f"Templates: {sum(1 for _ in iter_template_files())}")
    print(f"Referenced endpoints: {len(referenced)}")
    print(f"Missing endpoints: {len(missing)}")
    if missing:
        for ep in missing:
            locations = ", ".join(referenced[ep][:5])
            more = "" if len(referenced[ep]) <= 5 else f" (+{len(referenced[ep]) - 5} more)"
            print(f"- {ep}: {locations}{more}")
        raise SystemExit(1)

    print("OK")


if __name__ == "__main__":
    repo_root = Path(__file__).resolve().parents[1]
    os.chdir(repo_root)
    sys.path.insert(0, str(repo_root))
    main()
