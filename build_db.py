#!/usr/bin/env python3
"""Import graph.json (alansass-intel/graph@2) into LadybugDB.

Builds a compact, fully queryable graph with:
  * one Entity node table (all node fields preserved; score dims as columns)
  * one LINK relationship table carrying weight, type, confidence, provenance,
    stored forward-only by default (`WITH (storage_direction='fwd')`): this
    halves relationship storage (no backward CSR duplicate) and saves ~100 KiB;
    use --both if you need symmetric storage for undirected Cypher patterns
  * in-memory PK hash index enabled, on-disk default hash index disabled
    (the default on-disk PK hash index alone costs ~3.1 MB for 3,020 nodes)
  * numeric columns sized to their value ranges (INT8/INT16/BOOL), DOUBLE
    columns left as DOUBLE because LadybugDB's FLOAT_COMPRESSION compresses
    them better than FLOAT, and STRING enums left readable (they are
    dictionary-encoded internally and cost only a few pages).

Usage: python build_db.py [graph.json] [out.lbdb] [--both]
"""
import argparse, json, os, sys, shutil, tempfile, gc
import pyarrow as pa
import pyarrow.parquet as pq
import ladybug as lb

BASE = os.path.dirname(os.path.abspath(__file__))
ap = argparse.ArgumentParser()
ap.add_argument("src", nargs="?", default=os.path.join(BASE, "graph.json"))
ap.add_argument("out", nargs="?", default=os.path.join(BASE, "graph.lbdb"))
ap.add_argument("--both", action="store_true",
                help="store relationships in both directions (default: forward only)")
args = ap.parse_args()
SRC, OUT = args.src, args.out
STORAGE_DIRECTION = "both" if args.both else "fwd"

D = json.load(open(SRC))
N, E, enc = D["nodes"], D["edges"], D["encoding"]
etypes = enc["edge_type_table"]
provs = enc["provenance_table"]
assert len(N) == D["counts"]["nodes"] and len(E) == D["counts"]["edges"]

tmp = tempfile.mkdtemp(prefix="lb_import_")
try:
    def write(name, cols):
        p = os.path.join(tmp, name + ".parquet")
        pq.write_table(pa.table(cols), p)
        return p

    node_cols = {
        "id": [n[0] for n in N],
        "handle": [n[1] for n in N],
        "label": [n[2] for n in N],
        "kind": [n[3] for n in N],
        "x": pa.array([n[4] for n in N], type=pa.int16()),
        "y": pa.array([n[5] for n in N], type=pa.int16()),
        "pagerank": pa.array([n[6] for n in N], type=pa.float64()),
        "cluster": [n[7] for n in N],
        "bridge": [n[8] for n in N],
        "heat": pa.array([n[9] for n in N], type=pa.float64()),
        "evidence_coverage": pa.array([n[10] for n in N], type=pa.int8()),
        "mass": pa.array([n[11] for n in N], type=pa.int16()),
        "size": pa.array([n[12] for n in N], type=pa.float64()),
        "lc": [n[13] for n in N],
        "src": pa.array([n[14] for n in N], type=pa.int8()),
        "sub": [n[15] for n in N],
        "mfv": pa.array([n[16] for n in N], type=pa.int8()),
        "lq": pa.array([bool(n[17]) if n[17] is not None else None for n in N], type=pa.bool_()),
        "cc": pa.array([n[18] for n in N], type=pa.float64()),
        "sk": pa.array([n[19] for n in N], type=pa.list_(pa.string())),
        "vert": pa.array([n[20] for n in N], type=pa.list_(pa.string())),
    }
    for j, s in enumerate(enc["score_fields"]):
        node_cols[s] = pa.array(
            [n[21][j] if isinstance(n[21], list) else None for n in N], type=pa.float64()
        )
    node_pq = write("nodes", node_cols)

    edge_cols = {
        "from": [N[e[0]][0] for e in E],
        "to": [N[e[1]][0] for e in E],
        "weight": pa.array([e[2] for e in E], type=pa.int8()),
        "type": [etypes[e[3]] for e in E],
        "confidence": pa.array([e[4] for e in E], type=pa.float64()),
        "provenance": [provs[e[5]] for e in E],
    }
    edge_pq = write("edges", edge_cols)

    for f in (OUT, OUT + ".wal"):
        if os.path.exists(f):
            os.remove(f)

    db = lb.Database(OUT)
    conn = lb.Connection(db)
    # Requested settings: keep the PK index in RAM, don't write index pages to disk.
    conn.execute("CALL enable_in_memory_hash_index=true")
    conn.execute("CALL enable_default_hash_index=false")

    conn.execute("""
        CREATE NODE TABLE Entity(
            id STRING, handle STRING, label STRING, kind STRING,
            x INT16, y INT16, pagerank DOUBLE, cluster STRING, bridge BOOL,
            heat DOUBLE, evidence_coverage INT8, mass INT16, size DOUBLE,
            lc STRING, src INT8, sub STRING, mfv INT8, lq BOOL, cc DOUBLE,
            sk STRING[], vert STRING[],
            technical_authority DOUBLE, early_signal_velocity DOUBLE,
            network_centrality DOUBLE, bookmark_resonance DOUBLE,
            ecosystem_influence DOUBLE, consistency DOUBLE,
            PRIMARY KEY(id)
        )
    """)
    conn.execute(f"COPY Entity FROM '{node_pq}'")
    direction_clause = "" if args.both else " WITH (storage_direction='fwd')"
    conn.execute(f"""
        CREATE REL TABLE LINK(
            FROM Entity TO Entity,
            weight INT8, type STRING, confidence DOUBLE, provenance STRING
        ){direction_clause}
    """)
    conn.execute(f"COPY LINK FROM '{edge_pq}'")
    conn.execute("CHECKPOINT;")

    # Verify
    n_cnt = conn.execute("MATCH (e:Entity) RETURN count(*)").get_next()[0]
    e_cnt = conn.execute("MATCH ()-[r:LINK]->() RETURN count(*)").get_next()[0]
    assert n_cnt == len(N), (n_cnt, len(N))
    assert e_cnt == len(E), (e_cnt, len(E))
    idx = conn.execute("CALL show_indexes() RETURN *").get_as_df()
    assert len(idx) == 0, "expected no on-disk indexes"
    size = os.path.getsize(OUT)
    print(f"Built {OUT}: {size:,} bytes ({size/1024:.1f} KiB), "
          f"{n_cnt} nodes, {e_cnt} edges, "
          f"storage_direction={STORAGE_DIRECTION}, on-disk indexes: {len(idx)}")
finally:
    shutil.rmtree(tmp, ignore_errors=True)
