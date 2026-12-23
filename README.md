# graph.json → LadybugDB (forward-only)

Imported `graph.json` (`alansass-intel/graph@2`, 3,020 nodes, 6,034 edges) into
`graph.lbdb` with LadybugDB 0.24.1. Links are stored **forward only**
(`WITH (storage_direction='fwd')`).

## Files

| file | what it is |
|---|---|
| `graph.lbdb` | the imported, compressed LadybugDB database (**560.0 KiB**) |
| `graph_art.lbdb` | copy of `graph.lbdb` with an ART index on `Entity.label` (**+102,400 B**) |
| `art_index_measure.py` / `art_index_report.md` | reproduces and documents ART index overhead/benchmarks |
| `build_db.py` | reproducible importer (forward-only by default; `--both` builds symmetric) |
| `size_report.py` | compares source JSON vs DB size and prints per-column compression from `storage_info` |
| `run_demos.py` | runs the Cypher demo suite and writes `demo_results.md` + `demo_queries.cypher` |
| `demo_queries.cypher` | all demo queries, ready to paste into `lbug` / Python |
| `demo_results.md` | actual outputs and timings for every demo query |
| `graph.json` | original input, untouched |

Reproduce with:

```bash
uv venv .venv
uv pip install --python .venv/bin/python ladybug pandas pyarrow
.venv/bin/python build_db.py graph.json graph.lbdb          # forward-only, 560 KiB
.venv/bin/python size_report.py graph.json graph.lbdb
.venv/bin/python run_demos.py graph.lbdb demo_results.md
# optional symmetric build (660 KiB) for arbitrary undirected Cypher patterns:
.venv/bin/python build_db.py graph.json graph_both.lbdb --both
```

## Database build

The connection creates the database with exactly these settings:

```cypher
CALL enable_in_memory_hash_index=true;
CALL enable_default_hash_index=false;
```

Schema:

```cypher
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
);

CREATE REL TABLE LINK(
  FROM Entity TO Entity,
  weight INT8, type STRING, confidence DOUBLE, provenance STRING
) WITH (storage_direction='fwd');
```

Notes:

- All 3,020 entities and 6,034 directed edges were imported; row counts are
  asserted by `build_db.py`. Edge endpoints were decoded from the wire format's
  node indices to the stable `id` strings.
- `weight` (1–23), `mass`, `x`/`y`, `src`, `evidence_coverage`, `mfv` use
  range-sized integer types; `lq` (only ever `1` or `null`) is `BOOL`;
  `confidence`/scores/pagerank/heat/cc stay `DOUBLE` so 3-decimal values such
  as confidence `0.807` are preserved exactly.
- Categorical fields (`kind`, `cluster`, `lc`, edge `type`, `provenance`) are
  kept as readable `STRING`s; LadybugDB dictionary-encodes them internally, so
  they only cost a few pages.
- The wire-format node array position is not stored as a separate column;
  `id` is the primary key and relationship endpoints use it.
- **Forward-only tradeoff:** by default LadybugDB writes both a forward and a
  backward CSR for each relationship, duplicating endpoints and relationship
  properties. `storage_direction='fwd'` writes only the forward copy. Undirected
  Cypher patterns (`(a)-[r:LINK]-(b)`) are rejected on fwd-only tables, and some
  bound-node reverse traversals raise `Failed to get bwd data... storage BOTH`.
  Query in the stored direction, or scan forward edges and expand both endpoints
  (as demos 6 and 9a do). If you need arbitrary undirected traversal, build with
  `--both` (+102,400 B).

## Compression / database size

`size_report.py` results on this dataset:

| form | bytes | KiB | vs `graph.json` |
|---|---:|---:|---:|
| `graph.json` raw | 1,044,974 | 1020.5 | 1.00× |
| `graph.json` gzip -9 (not queryable) | 240,329 | 234.7 | 0.23× |
| nodes + edges only, JSON | 692,310 | 676.1 | 0.66× |
| nodes + edges only, gzip -9 | 162,176 | 158.4 | 0.16× |
| naive LadybugDB import (default on-disk PK index, symmetric rels) | 3,870,720 | 3,780.0 | 3.70× |
| optimized symmetric (`--both`) | 675,840 | 660.0 | 0.65× |
| **`graph.lbdb` (optimized + forward-only)** | **573,440** | **560.0** | **0.55×** |

Forward-only saves **102,400 B (15.2%)** over the symmetric build and halves the
relationship table: **204,800 → 102,400 B (50 pages → 25 pages)**, reducing
relationship storage from ~33.9 to ~17.0 bytes/edge. The DB is **6.75× smaller
than the naive import** and smaller than the core nodes+edges JSON alone.

Where the bytes go in `graph.lbdb` (`CALL disk_size_info()`):

| category | bytes | share |
|---|---:|---:|
| `node_table` (`Entity`) | 430,080 | 75.0% |
| `rel_table` (`LINK`, forward CSR only) | 102,400 | 17.9% |
| `free_space` | 16,384 | 2.9% |
| `metadata` | 16,384 | 2.9% |
| `header` + `catalog` | 8,192 | 1.4% |

Why it got small:

1. **Forward-only relationship storage.** Relationship properties and endpoints
   are no longer duplicated in a backward CSR: `storage_info()` shows only
   `fwd_*` columns (25 pages instead of 50). This alone saved 100 KiB.
2. **The on-disk PK hash index was the biggest cost.** In the naive import the
   default PK hash index alone used **3,170,304 B** (`primary_slots`
   2,097,152 B + `string_overflow` 1,052,672 B + headers) — more than 4.5× the
   actual graph data. Setting `enable_in_memory_hash_index=true` +
   `enable_default_hash_index=false` keeps PK lookup in RAM and writes **zero
   index pages** to disk (`show_indexes()` is empty).
3. **One generic `LINK` table instead of 15 typed rel tables.** Every rel table
   gets its own forward + backward CSR plus columns with a 4 KiB minimum page.
   Splitting into 15 typed relationship tables inflated a packed version of
   this graph to ~1.85 MiB; one `LINK` with a `type` column is ~3× smaller.
4. **Columnar bit-packing and float compression.** `storage_info()` reports, for
   example: `x`/`y` INT16 → `INTEGER_BITPACKING[13]` (2 pages each); `mass` →
   `INTEGER_BITPACKING[11]` (2 pages); `bridge` → 1 page boolean bitmap;
   `heat`/`cc` DOUBLE → 1 page each via `FLOAT_COMPRESSION[10]`/`[7]`;
   relation `weight` → `INTEGER_BITPACKING[5]`; confidence DOUBLE →
   `FLOAT_COMPRESSION[7]` with 44 exceptions. Low-cardinality strings become
   dictionary index/offset/data columns (e.g. `kind` costs 3 pages).
5. **Range-sized integer columns.** `lq` as INT64 was 6 uncompressed pages;
   as `BOOL` it becomes constant. Smaller types reduce bit widths.
6. **Remaining floor:** unique strings dominate (`id`, `label`, `handle`,
   `sub`) and LadybugDB stores string payload bytes uncompressed. A packed
   codes+sentinel variant can shave another ~90 KiB, but loses readable
   categorical values and exact NULL semantics.

## What the graph viz can't do — Cypher demos

The site's graph canvas is good at browsing clusters, lenses, search, and
individual edges/hover cards. It cannot run arbitrary joins, path searches,
negations, aggregations, or recomputed rankings. The demo suite
(`demo_queries.cypher`, full results in `demo_results.md`) is written for the
forward-only DB and shows:

| # | demo | result highlight |
|---|---|---|
| 1 | Constrained directed shortest path (Satya Nadella → GPT-4, confidence ≥ 0.9, excluding mention/quote edges) | 3 hops via `Microsoft → OpenAI` (or `TBPN → OpenAI`), 4 qualifying paths returned |
| 2 | Co-investment syndicates (intersect two investors' portfolios) | **Andreessen Horowitz + Y Combinator = 19 joint deals** (next: a16z + Khosla = 4) |
| 3 | Talent flow (`worked_at` → `works_at`, aggregate org pairs) | **OpenAI → Anthropic = 5 people** (Askell, Olsson, Daniela Amodei, Jack Clark, Jan Leike); Microsoft → Google DeepMind = 3 |
| 4 | Parallel relationship bundles (collapse multi-edges per pair) | **Brian Armstrong → Coinbase = 7 relation types**; Dario Amodei → Anthropic = 6; Dylan Field → Figma = 6 |
| 5 | Provenance / evidence audit by type + single-source share | `co_authored` has 354/354 edges tagged **“SEC EDGAR filing”** and `owns_shares_of`/`holder_of` 100% SEC — a source-file provenance quirk worth investigating; `affiliated` has 1,123/1,503 edges with no provenance |
| 6 | Anti-join: high-pagerank entities with **zero** edges at confidence ≥ 0.9 (scans forward edges, expands endpoints) | `org:informatica_and_hitachi_vantara` (pagerank .944), `org:softbank_group_corp` (.933), `org:bair` (.921), `project:lerobot` (.847) |
| 7 | Recompute the documented 6-dimension weighted composite (min 3 measured dims), rank under-indexed entities | Hidden gems: **Addy Osmani** composite .655 vs pagerank .258; Mat Velloso .651/.325; Craig Weiss .646/.277 |
| 8 | Co-authorship triangle counting (directed low→high co-author edges) | **801 triangles**; top participants: **Sam McCandlish 167**, Ilya Sutskever 139, Dario Amodei 125, Kamal Ndousse 118 |
| 9 | Cross-cluster brokers (expand each forward edge to both endpoints) + directed cluster matrix | OpenAI touches **8 clusters / 112 cross-cluster neighbors**; c1→c3 is the largest inter-cluster flow (299 edges) |
| 10 | Multi-board directors (aggregate `board_member_of`) | Craig H Barratt, Kelly A Kramer, Mark D Mclaughlin each sit on 3 boards; 7 others on 2 (incl. Elon Musk: Tesla, OpenAI) |

Every query in `demo_queries.cypher` runs in ≤ ~61 ms on `graph.lbdb` (most
under 20 ms), with no server process — an embedded single-file database.

### Quick query example

```python
import ladybug as lb
db = lb.Database("graph.lbdb", read_only=True)
conn = lb.Connection(db)
conn.execute("CALL enable_in_memory_hash_index=true")
conn.execute("CALL enable_default_hash_index=false")
print(conn.execute("""
  MATCH (i1:Entity)-[:LINK {type:'invested_in'}]->(c:Entity)
        <-[:LINK {type:'invested_in'}]-(i2:Entity)
  WHERE i1.id < i2.id
  RETURN i1.label, i2.label, count(DISTINCT c) AS joint_deals
  ORDER BY joint_deals DESC LIMIT 5
""").get_as_df())
```
