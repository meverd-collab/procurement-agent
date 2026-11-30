from __future__ import annotations
import json, os, sys
from pathlib import Path
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT/"src"))
from procurement_agent import explain, report, tools
from procurement_agent.agents import supervisor

def main() -> None:
    data_dir=Path(os.getenv("DATA_DIR","."))
    suppliers=tools.load_suppliers(data_dir/"suppliers.csv")
    inventory=tools.load_inventory(data_dir/"inventory.csv")
    proposals=[]
    for item in inventory:
        proposal=supervisor(item,suppliers)
        proposal.explanation=explain.explain(proposal)
        proposals.append(proposal)
    output_dir=Path(os.getenv("OUTPUT_DIR","output")); output_dir.mkdir(parents=True,exist_ok=True)
    markdown=report.to_markdown(proposals)
    (output_dir/"report.md").write_text(markdown,encoding="utf-8")
    (output_dir/"proposals.json").write_text(json.dumps([p.to_dict() for p in proposals],indent=2,ensure_ascii=False),encoding="utf-8")
    print(markdown)
    summary=os.getenv("GITHUB_STEP_SUMMARY")
    if summary:
        with open(summary,"a",encoding="utf-8") as handle: handle.write(markdown)

if __name__=="__main__": main()
