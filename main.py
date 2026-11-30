import json
import os
import sys
from dataclasses import asdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent / "src"))
from procurement_agent import tools, agents, explain, report  # noqa: E402


def main() -> None:
    data = Path(os.getenv("DATA_DIR", "data"))
    suppliers = tools.load_suppliers(data / "suppliers.csv")
    inventory = tools.load_inventory(data / "inventory.csv")
    proposals = []
    for inv in inventory:
        p = agents.supervisor(inv, suppliers)
        p.explanation = explain.explain(p)
        proposals.append(p)
    out = Path("output")
    out.mkdir(exist_ok=True)
    md = report.to_markdown(proposals)
    (out / "report.md").write_text(md, encoding="utf-8")
    (out / "proposals.json").write_text(
        json.dumps([asdict(p) for p in proposals], indent=2, ensure_ascii=False), encoding="utf-8")
    print(md)
    summary = os.getenv("GITHUB_STEP_SUMMARY")
    if summary:
        with open(summary, "a", encoding="utf-8") as f:
            f.write(md)


if __name__ == "__main__":
    main()
