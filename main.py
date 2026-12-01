import json
import os
from dataclasses import asdict
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))

from procurement_agent import agents, explain, report, tools
from procurement_agent.manager_report import build_manager_report


def main() -> None:
    data = Path(os.getenv("DATA_DIR", str(ROOT))).expanduser()
    if not data.is_absolute():
        data = (ROOT / data).resolve()
    suppliers_path = data / "suppliers.csv"
    inventory_path = data / "inventory.csv"
    if not suppliers_path.is_file() or not inventory_path.is_file():
        raise FileNotFoundError(
            f"Expected suppliers.csv and inventory.csv in {data}. "
            "Set DATA_DIR to the directory containing both files."
        )

    suppliers = tools.load_suppliers(suppliers_path)
    inventory = tools.load_inventory(inventory_path)
    proposals = []
    for inv in inventory:
        proposal = agents.supervisor(inv, suppliers)
        proposal.explanation = explain.explain(proposal)
        proposals.append(proposal)

    out = ROOT / "output"
    out.mkdir(exist_ok=True)
    markdown = report.to_markdown(proposals)
    (out / "report.md").write_text(markdown, encoding="utf-8")
    (out / "proposals.json").write_text(
        json.dumps([asdict(p) for p in proposals], indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
    envelope = build_manager_report(
        proposals, data, demo=os.getenv("DEMO_MODE", "").lower() == "true"
    )
    (out / "manager-report.json").write_text(
        json.dumps(envelope, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    print(markdown)
    summary = os.getenv("GITHUB_STEP_SUMMARY")
    if summary:
        with open(summary, "a", encoding="utf-8") as file:
            file.write(markdown)


if __name__ == "__main__":
    main()
