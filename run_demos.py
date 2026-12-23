#!/usr/bin/env python3
"""Run the Cypher demo suite against graph.lbdb and write demo_results.md."""
import os, time, sys
import ladybug as lb
import pandas as pd

BASE = os.path.dirname(os.path.abspath(__file__))
DB = sys.argv[1] if len(sys.argv) > 1 else os.path.join(BASE, "graph.lbdb")
OUT = sys.argv[2] if len(sys.argv) > 2 else os.path.join(BASE, "demo_results.md")
CYPHER_OUT = os.path.join(BASE, "demo_queries.cypher")

DEMOS = [
("1. Constrained directed shortest path",
 "Viz can trace edges by eye; it cannot run a constrained shortest-path search over named endpoints with a confidence/type filter and return all qualifying paths. Forward-only storage traverses stored edge direction (Satya -> Microsoft/TBPN -> OpenAI -> GPT-4).",
"""
MATCH p = (a:Entity {id:'person:satyanadella'})-[*1..4]->(b:Entity {id:'model:gpt_4'})
WHERE all(r IN relationships(p)
          WHERE r.confidence >= 0.9
            AND NOT r.type IN ['mentioned','quoted','co_mentioned'])
RETURN length(p) AS hops,
       list_transform(nodes(p), x -> x.label) AS path,
       list_transform(relationships(p), r -> r.type) AS edge_types,
       list_transform(relationships(p), r -> r.confidence) AS confidences
ORDER BY hops
LIMIT 5
"""),
("2. Co-investment syndicates",
 "Viz shows one investor's neighborhood at a time; it cannot intersect two investors' portfolios and rank pairs by joint deals.",
"""
MATCH (i1:Entity)-[:LINK {type:'invested_in'}]->(c:Entity)<-[:LINK {type:'invested_in'}]-(i2:Entity)
WHERE i1.id < i2.id
RETURN i1.label AS investor_a, i2.label AS investor_b,
       count(DISTINCT c) AS joint_deals,
       collect(DISTINCT c.label)[0..4] AS examples
ORDER BY joint_deals DESC, investor_a
LIMIT 10
"""),
("3. Talent flow between organizations",
 "Viz cannot join a person's 'worked_at' history to their current 'works_at' employer and aggregate org-to-org movement.",
"""
MATCH (p:Entity)-[:LINK {type:'worked_at'}]->(a:Entity)
MATCH (p)-[:LINK {type:'works_at'}]->(b:Entity)
WHERE a.id <> b.id
RETURN a.label AS from_org, b.label AS to_org,
       count(DISTINCT p) AS movers,
       collect(DISTINCT p.label)[0..5] AS examples
ORDER BY movers DESC, from_org
LIMIT 10
"""),
("4. Parallel relationship bundles",
 "Viz draws many overlapping edges between the same two nodes; Cypher collapses the bundle into one row and shows all relationship types that exist for a pair.",
"""
MATCH (a:Entity)-[r:LINK]->(b:Entity)
WITH a, b, count(r) AS edge_count, collect(r.type) AS types
WHERE edge_count > 1
RETURN a.label AS entity, b.label AS counterpart, edge_count, types
ORDER BY edge_count DESC, entity
LIMIT 12
"""),
("5a. Provenance & confidence by relationship type",
 "Viz shows one edge's tooltip, not aggregate source coverage or mean confidence across an edge class.",
"""
MATCH ()-[r:LINK]->()
RETURN r.type AS rel_type, count(*) AS edges,
       count(DISTINCT r.provenance) AS provenances,
       CAST(sum(CASE WHEN r.provenance IS NULL THEN 1 ELSE 0 END) AS INT64) AS unprovenanced,
       round(avg(r.confidence), 3) AS avg_confidence,
       min(r.confidence) AS min_confidence
ORDER BY edges DESC
"""),
("5b. Single-source dependency audit",
 "A group-by/share calculation over provenance finds edge classes dominated by one source (and catches a surprising provenance mapping in the source file).",
"""
MATCH ()-[r:LINK]->()
WHERE r.provenance IS NOT NULL
WITH r.type AS rel_type, r.provenance AS prov, count(*) AS n
WITH rel_type, collect({prov:prov, n:n}) AS rows, CAST(sum(n) AS INT64) AS sourced_edges
UNWIND rows AS row
WITH rel_type, sourced_edges, row
WHERE row.n > 0.4 * sourced_edges
RETURN rel_type, sourced_edges,
       row.prov AS dominant_source, row.n AS n,
       round(100.0 * row.n / sourced_edges, 1) AS pct
ORDER BY pct DESC, sourced_edges DESC
"""),
("6. High-authority entities with no high-confidence edge",
 "A negation / anti-join over the whole graph: big nodes on the map can look authoritative while every touching edge is below 0.9 confidence. This scans forward edges once and emits both endpoint ids, so it needs no backward CSR.",
"""
MATCH (a:Entity)-[r:LINK]->(b:Entity)
WHERE r.confidence >= 0.9
WITH collect(DISTINCT a.id) + collect(DISTINCT b.id) AS strong_ids
MATCH (e:Entity)
WHERE e.pagerank IS NOT NULL AND NOT e.id IN strong_ids
RETURN e.id, e.label, e.kind, e.cluster, round(e.pagerank, 3) AS pagerank
ORDER BY pagerank DESC
LIMIT 12
"""),
("7. Re-scored 'hidden gems' from the six score dimensions",
 "Viz exposes the precomputed pagerank and size; it cannot recompute the documented composite score with a minimum-measured-dims rule and rank under-indexed entities.",
"""
MATCH (e:Entity)
WHERE e.pagerank IS NOT NULL
WITH e,
  (CASE WHEN e.technical_authority IS NOT NULL THEN 1 ELSE 0 END +
   CASE WHEN e.early_signal_velocity IS NOT NULL THEN 1 ELSE 0 END +
   CASE WHEN e.network_centrality IS NOT NULL THEN 1 ELSE 0 END +
   CASE WHEN e.bookmark_resonance IS NOT NULL THEN 1 ELSE 0 END +
   CASE WHEN e.ecosystem_influence IS NOT NULL THEN 1 ELSE 0 END +
   CASE WHEN e.consistency IS NOT NULL THEN 1 ELSE 0 END) AS dims,
  (coalesce(e.technical_authority,0)*0.25 +
   coalesce(e.early_signal_velocity,0)*0.15 +
   coalesce(e.network_centrality,0)*0.20 +
   coalesce(e.bookmark_resonance,0)*0.10 +
   coalesce(e.ecosystem_influence,0)*0.20 +
   coalesce(e.consistency,0)*0.10) AS composite
WHERE dims >= 3 AND e.pagerank < 0.35
RETURN e.id, e.label, e.kind, e.cluster,
       round(composite, 3) AS composite, round(e.pagerank, 3) AS pagerank, dims
ORDER BY composite DESC
LIMIT 12
"""),
("8a. Co-authorship triangle count",
 "Viz draws the co-authorship graph but cannot count triangles (cliques of three researchers). In this dataset every co_authored edge runs from lower to higher id, so a directed 3-hop pattern counts all undirected triangles without backward storage.",
"""
MATCH (a:Entity)-[:LINK {type:'co_authored'}]->(b:Entity)
      -[:LINK {type:'co_authored'}]->(c:Entity),
      (a)-[:LINK {type:'co_authored'}]->(c:Entity)
RETURN count(*) AS coauthor_triangles
"""),
("8b. Most embedded co-authors (triangle participation)",
 "Unwinding each triangle to its members ranks researchers by how many closed triangles they sit in — a clique metric not available as a property or visual cue.",
"""
MATCH (a:Entity)-[:LINK {type:'co_authored'}]->(b:Entity)
      -[:LINK {type:'co_authored'}]->(c:Entity),
      (a)-[:LINK {type:'co_authored'}]->(c:Entity)
UNWIND [a,b,c] AS x
RETURN x.id AS id, x.label AS label, count(*) AS triangles
ORDER BY triangles DESC, x.id
LIMIT 10
"""),
("9a. Cross-cluster brokers",
 "Viz can highlight 'bridge' nodes and clusters, but cannot rank every node by how many distinct clusters it touches. Each stored forward edge is scanned once and expanded to both endpoint views, recovering undirected broker stats without backward storage.",
"""
MATCH (a:Entity)-[r:LINK]->(b:Entity)
WHERE a.cluster <> b.cluster
UNWIND [{src:a, dst:b}, {src:b, dst:a}] AS pair
WITH pair.src AS e, pair.dst AS o, r
RETURN e.id AS id, e.label AS label, e.kind AS kind, e.cluster AS cluster,
       count(DISTINCT o.cluster) AS clusters_touched,
       count(DISTINCT o) AS cross_cluster_neighbors,
       round(avg(r.confidence), 3) AS avg_confidence
ORDER BY clusters_touched DESC, cross_cluster_neighbors DESC
LIMIT 12
"""),
("9b. Cluster-to-cluster edge matrix (directed)",
 "The aggregate matrix of directed inter-cluster links is a group-by the map itself never displays as numbers.",
"""
MATCH (a:Entity)-[r:LINK]->(b:Entity)
WHERE a.cluster <> b.cluster
RETURN a.cluster AS from_cluster, b.cluster AS to_cluster,
       count(*) AS edges, round(avg(r.confidence), 3) AS avg_confidence
ORDER BY edges DESC
LIMIT 12
"""),
("10. Multi-board directors",
 "Aggregating board_member_of edges finds directors holding multiple seats; the graph shows individual links, not a ranked director-to-board table.",
"""
MATCH (p:Entity)-[:LINK {type:'board_member_of'}]->(c:Entity)
RETURN p.id, p.label, count(DISTINCT c) AS boards,
       collect(DISTINCT c.label) AS companies
ORDER BY boards DESC, p.label
LIMIT 10
"""),
]

def md_table(df):
    cols = [str(c) for c in df.columns]
    lines = ["| " + " | ".join(cols) + " |",
             "| " + " | ".join(["---"] * len(cols)) + " |"]
    for _, row in df.iterrows():
        vals = []
        for v in row:
            if isinstance(v, float) and pd.isna(v):
                s = "null"
            elif v is None:
                s = "null"
            elif isinstance(v, list):
                s = "[" + ", ".join(str(x) for x in v) + "]"
            else:
                s = str(v)
            vals.append(s.replace("|", "\\|").replace("\n", " "))
        lines.append("| " + " | ".join(vals) + " |")
    return "\n".join(lines)

db = lb.Database(DB, read_only=True)
conn = lb.Connection(db)
conn.execute("CALL enable_in_memory_hash_index=true")
conn.execute("CALL enable_default_hash_index=false")

out = ["# Cypher demo results", "", f"Database: `{DB}`", ""]
cypher_sections = []
for title, why, query in DEMOS:
    t0 = time.perf_counter()
    res = conn.execute(query).get_as_df()
    ms = (time.perf_counter() - t0) * 1000
    print(f"\n=== {title}  ({len(res)} rows, {ms:.1f} ms)")
    print(res.to_string(index=False))
    out += [f"## {title}", "", why.strip(), "", "```cypher", query.strip(), "```", "",
            f"*Rows: {len(res)} · wall time: {ms:.1f} ms*", "", md_table(res), ""]
    cypher_sections.append(f"// {title}\n// {why.strip()}\n{query.strip()}\n")

with open(OUT, "w") as f:
    f.write("\n".join(out))
with open(CYPHER_OUT, "w") as f:
    f.write("// Cypher demo suite for graph.lbdb (run with LadybugDB)\n\n" + "\n".join(cypher_sections))
print(f"\nWrote {OUT} and {CYPHER_OUT}")
