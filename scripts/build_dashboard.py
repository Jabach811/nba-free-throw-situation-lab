import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    data = json.loads((ROOT / "data" / "dashboard-data.json").read_text(encoding="utf-8"))
    payload = json.dumps(data, separators=(",", ":"), ensure_ascii=False).replace("<", "\\u003c")
    template = (ROOT / "templates" / "dashboard.html").read_text(encoding="utf-8")
    if "__DASHBOARD_DATA__" not in template:
        raise RuntimeError("dashboard template is missing its data placeholder")
    output = template.replace("__DASHBOARD_DATA__", payload)
    (ROOT / "index.html").write_text(output, encoding="utf-8")
    print(f"Wrote index.html ({len(output):,} characters)")


if __name__ == "__main__":
    main()
