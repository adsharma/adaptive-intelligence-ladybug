#!/usr/bin/env python3
"""Print storage/compression breakdown for graph.lbdb vs source graph.json."""
import json, os, gzip, sys
import ladybug as lb

BASE = os.path.dirname(os.path.abspath(__file__))
SRC = sys.argv[1] if len(sys.argv) > 1 else os.path.join(BASE, "graph.json")
DB  = sys.argv[2] if len(sys.argv) > 2 else os.path.join(BASE, "graph.lbdb")

raw = open(SRC, "rb").read()
g = json.loads(raw)
core = json.dumps({"nodes": g["nodes"], "edges": g["edges"]}, separators=(",", ":")).encode()
print("SOURCE")
print(f"  graph.json               {len(raw):>9,d} B  ({len(raw)/1024:.1f} KiB)")
print(f"  graph.json gzip -9       {len(gzip.compress(raw,9)):>9,d} B")
print(f"  nodes+edges JSON only    {len(core):>9,d} B  ({len(core)/1024:.1f} KiB)")
print(f"  nodes+edges JSON gzip -9 {len(gzip.compress(core,9)):>9,d} B")
print(f"  graph.lbdb               {os.path.getsize(DB):>9,d} B  ({os.path.getsize(DB)/1024:.1f} KiB)")
print(f"  lbdb / graph.json        {os.path.getsize(DB)/len(raw):.3f}x")
print(f"  lbdb / core JSON         {os.path.getsize(DB)/len(core):.3f}x")

db = lb.Database(DB, read_only=True)
conn = lb.Connection(db)
conn.execute("CALL enable_in_memory_hash_index=true")
conn.execute("CALL enable_default_hash_index=false")
dsi = conn.execute("CALL disk_size_info() RETURN *").get_as_df()
total = int(dsi.loc[dsi.category == "total", "size_bytes"].iloc[0])
print("\nON-DISK PAGES BY CATEGORY (disk_size_info)")
for cat, n in (dsi.groupby("category")["size_bytes"].sum().sort_values(ascending=False).items()):
    print(f"  {cat:14s} {int(n):>9,d} B  {int(n)/total*100:5.1f}%")
print("\nNODE COLUMN COMPRESSION (selected)")
node = conn.execute("CALL storage_info('Entity') RETURN *").get_as_df()
node = node[node.table_type == "NODE"]
for _, r in node.iterrows():
    if r.column_name in ("id", "label", "x", "y", "mass", "pagerank", "heat", "cc", "technical_authority", "evidence_coverage", "lq", "bridge"):
        print(f"  {r.column_name:22s} {r.data_type:8s} pages={int(r.num_pages):>2d}  {r.compression}")
rel = conn.execute("CALL storage_info('LINK') RETURN *").get_as_df()
direction = "both" if any(c.startswith("bwd_") for c in rel.column_name) else "fwd (forward-only)"
print(f"\nRELATIONSHIP COLUMN COMPRESSION (storage_direction={direction})")
for _, r in rel[rel.column_name.str.startswith("fwd_")].iterrows():
    print(f"  {r.column_name:22s} {r.data_type:11s} pages={int(r.num_pages):>2d}  {r.compression}")
print(f"\nEntity pages: {int(node.num_pages.sum())}  LINK pages: {int(rel.num_pages.sum())}  storage_direction={direction}")
