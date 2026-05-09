import json
from pathlib import Path

nodes_path = Path("data/processed/detail/penalty/penalty_nodes.jsonl")
edges_path = Path("data/processed/detail/penalty/penalty_edges.jsonl")

node_ids = set()
for line in nodes_path.open(encoding="utf-8"):
    r = json.loads(line)
    node_ids.add(r["penalty_id"])

missing = []
for line in edges_path.open(encoding="utf-8"):
    e = json.loads(line)
    if e["target_id"] not in node_ids:
        missing.append(e)

print("nodes:", len(node_ids))
print("missing edge targets:", len(missing))

for e in missing[:10]:
    print(e)