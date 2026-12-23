#!/usr/bin/env python3
"""Copy graph.lbdb, add an ART index on Entity.label (entity names), measure overhead & lookups."""
import os, gc, shutil, statistics, time
import ladybug as lb

BASE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(BASE, "graph.lbdb")
DST = os.path.join(BASE, "graph_art.lbdb")

# 1. Fresh copy + create ART index on the shared name column (people + companies + others)
for f in (DST, DST + ".wal"):
    if os.path.exists(f):
        os.remove(f)
shutil.copy2(SRC, DST)

db = lb.Database(DST)
conn = lb.Connection(db)
conn.execute("CALL enable_in_memory_hash_index=true")
conn.execute("CALL enable_default_hash_index=false")
t0 = time.perf_counter()
conn.execute("CREATE ART INDEX idx_entity_label FOR (e:Entity) ON (e.label)")
build_ms = (time.perf_counter() - t0) * 1000
conn.execute("CHECKPOINT;")
del conn, db
gc.collect()

# 2. Inspect persisted index overhead
db = lb.Database(DST, read_only=True)
conn = lb.Connection(db)
conn.execute("CALL enable_in_memory_hash_index=true")
conn.execute("CALL enable_default_hash_index=false")
idx = conn.execute("CALL show_indexes() RETURN *").get_as_df()
dsi = conn.execute("CALL disk_size_info() RETURN *").get_as_df()
total = int(dsi.loc[dsi.category == "total", "size_bytes"].iloc[0])
tree = int(dsi.loc[dsi.name == "Entity.idx_entity_label:tree", "size_bytes"].iloc[0])
tree_pages = int(dsi.loc[dsi.name == "Entity.idx_entity_label:tree", "num_pages"].iloc[0])
n_rows = conn.execute("MATCH (e:Entity) RETURN count(*)").get_next()[0]
distinct_names = conn.execute("MATCH (e:Entity) RETURN count(DISTINCT e.label)").get_next()[0]
kinds = conn.execute("MATCH (e:Entity) WHERE e.kind IN ['person','company'] RETURN count(*)").get_next()[0]

print(f"source db:            {SRC}  {os.path.getsize(SRC):,} B")
print(f"indexed db:           {DST}  {os.path.getsize(DST):,} B")
print(f"file size delta:      {os.path.getsize(DST)-os.path.getsize(SRC):,} B "
      f"({(os.path.getsize(DST)/os.path.getsize(SRC)-1)*100:.2f}%)")
print(f"ART tree pages/bytes: {tree_pages} pages / {tree:,} B")
print(f"extra free space:     {int(dsi.loc[dsi.name=='free_pages','size_bytes'].iloc[0]) - 16384:,} B")
print(f"index build time:     {build_ms:.2f} ms")
print(f"rows={n_rows}, distinct labels={distinct_names}, person+company rows={kinds}")
print(f"tree B/row:           {tree/n_rows:.2f}; file delta B/row: {(os.path.getsize(DST)-os.path.getsize(SRC))/n_rows:.2f}")
print("indexes:")
print(idx[["table_name","index_name","index_type","property_names","index_definition"]].to_string(index=False))

# 3. Lookup timing: baseline vs ART
LOOKUPS = {
  "point OpenAI": "MATCH (e:Entity) WHERE e.label = 'OpenAI' RETURN e.id, e.label",
  "point Elon Musk": "MATCH (e:Entity) WHERE e.label = 'Elon Musk' RETURN e.id, e.label",
  "point Microsoft": "MATCH (e:Entity) WHERE e.label = 'Microsoft' RETURN e.id, e.label",
  "point nonexistent": "MATCH (e:Entity) WHERE e.label = 'No Such Name' RETURN e.id",
  "kind+name": "MATCH (e:Entity) WHERE e.kind = 'person' AND e.label = 'Elon Musk' RETURN e.id",
  "range A-C count": "MATCH (e:Entity) WHERE e.label >= 'A' AND e.label < 'C' RETURN count(*)",
  "prefix Al count": "MATCH (e:Entity) WHERE e.label STARTS WITH 'Al' RETURN count(*)",
}

def connect(path):
    db = lb.Database(path, read_only=True)
    c = lb.Connection(db)
    c.execute("CALL enable_in_memory_hash_index=true")
    c.execute("CALL enable_default_hash_index=false")
    return db, c

def consume(c, q):
    r = c.execute(q)
    n = 0
    while r.has_next():
        r.get_next(); n += 1
    return n

print("\nlookup timings (median over 200 executions, ms):")
print(f"{'query':20s} {'base':>8s} {'ART':>8s} {'speedup':>8s} {'rows':>5s}")
for name, q in LOOKUPS.items():
    med = {}
    rows = None
    for label, path in (("base", SRC), ("ART", DST)):
        db, c = connect(path)
        rows = consume(c, q)  # warm-up
        ts = []
        for _ in range(200):
            t = time.perf_counter(); consume(c, q); ts.append((time.perf_counter()-t)*1000)
        med[label] = statistics.median(ts)
        del c, db; gc.collect()
    print(f"{name:20s} {med['base']:8.3f} {med['ART']:8.3f} {med['base']/med['ART']:7.2f}x {rows:5d}")

ex = conn.execute("EXPLAIN MATCH (e:Entity) WHERE e.label = 'OpenAI' RETURN e.id").get_as_df().iloc[0,0]
print("\nEXPLAIN equality uses ART index:", "Index: ART" in ex)
del conn; gc.collect()
