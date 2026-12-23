# Cypher demo results

Database: `/tmp/alansass/graph.lbdb`

## 1. Constrained directed shortest path

Viz can trace edges by eye; it cannot run a constrained shortest-path search over named endpoints with a confidence/type filter and return all qualifying paths. Forward-only storage traverses stored edge direction (Satya -> Microsoft/TBPN -> OpenAI -> GPT-4).

```cypher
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
```

*Rows: 4 · wall time: 37.5 ms*

| hops | path | edge_types | confidences |
| --- | --- | --- | --- |
| 3 | [Satya Nadella, TBPN, OpenAI, Gpt-4] | [affiliated, affiliated, built] | [0.9, 0.9, 0.9] |
| 3 | [Satya Nadella, Microsoft, OpenAI, Gpt-4] | [board_member_of, affiliated, built] | [0.95, 0.9, 0.9] |
| 3 | [Satya Nadella, Microsoft, OpenAI, Gpt-4] | [works_at, affiliated, built] | [0.95, 0.9, 0.9] |
| 4 | [Satya Nadella, TBPN, Microsoft, OpenAI, Gpt-4] | [affiliated, affiliated, affiliated, built] | [0.9, 0.9, 0.9, 0.9] |

## 2. Co-investment syndicates

Viz shows one investor's neighborhood at a time; it cannot intersect two investors' portfolios and rank pairs by joint deals.

```cypher
MATCH (i1:Entity)-[:LINK {type:'invested_in'}]->(c:Entity)<-[:LINK {type:'invested_in'}]-(i2:Entity)
WHERE i1.id < i2.id
RETURN i1.label AS investor_a, i2.label AS investor_b,
       count(DISTINCT c) AS joint_deals,
       collect(DISTINCT c.label)[0..4] AS examples
ORDER BY joint_deals DESC, investor_a
LIMIT 10
```

*Rows: 10 · wall time: 19.9 ms*

| investor_a | investor_b | joint_deals | examples |
| --- | --- | --- | --- |
| Andreessen Horowitz | Y Combinator | 19 | [Astranis, Astro Mechanica, Benchling, Coinbase] |
| Andreessen Horowitz | Khosla Ventures | 4 | [Cognition (Devin, Windsurf), OpenAI, SpaceX, Stripe] |
| Andreessen Horowitz | Justine Moore | 2 | [Black Forest Labs, ElevenLabs] |
| Khosla Ventures | Y Combinator | 2 | [OpenAI, Stripe] |
| Alexis Ohanian | Alfred Lin | 1 | [Reddit] |
| Alfred Lin | Oege de Moor | 1 | [Sequoia Capital] |
| Andreessen Horowitz | Steve Jurvetson | 1 | [SpaceX] |
| Andreessen Horowitz | Sawyer Merritt | 1 | [Twitter] |
| Andreessen Horowitz | Sam Altman | 1 | [OpenAI] |
| Ben Horowitz | Michael Truell | 1 | [Andreessen Horowitz] |

## 3. Talent flow between organizations

Viz cannot join a person's 'worked_at' history to their current 'works_at' employer and aggregate org-to-org movement.

```cypher
MATCH (p:Entity)-[:LINK {type:'worked_at'}]->(a:Entity)
MATCH (p)-[:LINK {type:'works_at'}]->(b:Entity)
WHERE a.id <> b.id
RETURN a.label AS from_org, b.label AS to_org,
       count(DISTINCT p) AS movers,
       collect(DISTINCT p.label)[0..5] AS examples
ORDER BY movers DESC, from_org
LIMIT 10
```

*Rows: 10 · wall time: 9.9 ms*

| from_org | to_org | movers | examples |
| --- | --- | --- | --- |
| OpenAI | Anthropic | 5 | [Amanda Askell, Catherine Olsson, Daniela Amodei, Jack Clark, Jan Leike] |
| Microsoft | Google DeepMind | 3 | [Michael Xieyang Liu, Pushmeet Kohli, Pratik Joshi] |
| Anthropic | OpenAI | 2 | [Cat Wu, Thariq Shihipar] |
| Carnegie Mellon | Google DeepMind | 2 | [Pratik Joshi, Zoubin Ghahramani] |
| Google | Anthropic | 2 | [Alex Palcuie, Robert Bye] |
| Google DeepMind | Anthropic | 2 | [Catherine Olsson, Julian Schrittwieser] |
| Hugging Face | Google DeepMind | 2 | [Philipp Schmid, Omar Sanseviero] |
| Stripe | Anthropic | 2 | [Daniela Amodei, Jarred Sumner] |
| Advanced Micro Devices | Synaptics, Inc | 1 | [Rick Bergman] |
| Anthropic | Google DeepMind | 1 | [Vihan Jain] |

## 4. Parallel relationship bundles

Viz draws many overlapping edges between the same two nodes; Cypher collapses the bundle into one row and shows all relationship types that exist for a pair.

```cypher
MATCH (a:Entity)-[r:LINK]->(b:Entity)
WITH a, b, count(r) AS edge_count, collect(r.type) AS types
WHERE edge_count > 1
RETURN a.label AS entity, b.label AS counterpart, edge_count, types
ORDER BY edge_count DESC, entity
LIMIT 12
```

*Rows: 12 · wall time: 6.1 ms*

| entity | counterpart | edge_count | types |
| --- | --- | --- | --- |
| Brian Armstrong | Coinbase | 7 | [founded, works_at, board_member_of, affiliated, owns_shares_of, quoted, mentioned] |
| Dario Amodei | Anthropic | 6 | [founded, works_at, board_member_of, affiliated, owns_shares_of, quoted] |
| Dylan Field | Figma | 6 | [founded, works_at, board_member_of, affiliated, owns_shares_of, holder_of] |
| Mark Pincus | Zynga | 6 | [founded, board_member_of, affiliated, owns_shares_of, holder_of, worked_at] |
| Matthew Prince | Cloudflare | 6 | [founded, works_at, board_member_of, affiliated, owns_shares_of, advises] |
| Alexander C Karp | Palantir | 5 | [works_at, board_member_of, affiliated, owns_shares_of, holder_of] |
| Brian M Venturo | CoreWeave | 5 | [works_at, board_member_of, affiliated, owns_shares_of, holder_of] |
| Brookes Michael Cannon | Atlassian | 5 | [works_at, board_member_of, affiliated, owns_shares_of, holder_of] |
| Daniela Amodei | Anthropic | 5 | [founded, works_at, board_member_of, affiliated, owns_shares_of] |
| Frederick Ernest Ehrsam | Coinbase | 5 | [founded, board_member_of, affiliated, owns_shares_of, holder_of] |
| Jensen Huang | NVIDIA | 5 | [founded, works_at, board_member_of, affiliated, mentioned] |
| Lawrence Joseph Ellison | Oracle Corporation | 5 | [works_at, board_member_of, affiliated, owns_shares_of, holder_of] |

## 5a. Provenance & confidence by relationship type

Viz shows one edge's tooltip, not aggregate source coverage or mean confidence across an edge class.

```cypher
MATCH ()-[r:LINK]->()
RETURN r.type AS rel_type, count(*) AS edges,
       count(DISTINCT r.provenance) AS provenances,
       CAST(sum(CASE WHEN r.provenance IS NULL THEN 1 ELSE 0 END) AS INT64) AS unprovenanced,
       round(avg(r.confidence), 3) AS avg_confidence,
       min(r.confidence) AS min_confidence
ORDER BY edges DESC
```

*Rows: 15 · wall time: 14.1 ms*

| rel_type | edges | provenances | unprovenanced | avg_confidence | min_confidence |
| --- | --- | --- | --- | --- | --- |
| affiliated | 1503 | 18 | 1123 | 0.877 | 0.6 |
| mentioned | 1241 | 7 | 0 | 0.696 | 0.6 |
| works_at | 733 | 14 | 24 | 0.915 | 0.6 |
| board_member_of | 595 | 5 | 0 | 0.949 | 0.85 |
| quoted | 369 | 2 | 0 | 0.805 | 0.8 |
| co_authored | 354 | 1 | 0 | 0.75 | 0.75 |
| worked_at | 270 | 10 | 0 | 0.853 | 0.6 |
| invested_in | 225 | 4 | 37 | 0.912 | 0.75 |
| owns_shares_of | 181 | 1 | 0 | 0.95 | 0.95 |
| founded | 161 | 10 | 6 | 0.873 | 0.7 |
| built | 151 | 11 | 59 | 0.9 | 0.65 |
| co_mentioned | 133 | 1 | 0 | 0.75 | 0.75 |
| holder_of | 106 | 1 | 0 | 0.9 | 0.9 |
| advises | 10 | 4 | 0 | 0.887 | 0.85 |
| acquired | 2 | 2 | 0 | 0.86 | 0.86 |

## 5b. Single-source dependency audit

A group-by/share calculation over provenance finds edge classes dominated by one source (and catches a surprising provenance mapping in the source file).

```cypher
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
```

*Rows: 13 · wall time: 10.7 ms*

| rel_type | sourced_edges | dominant_source | n | pct |
| --- | --- | --- | --- | --- |
| co_authored | 354 | SEC EDGAR filing | 354 | 100.0 |
| owns_shares_of | 181 | SEC EDGAR filing | 181 | 100.0 |
| co_mentioned | 133 | Daily briefing | 133 | 100.0 |
| holder_of | 106 | SEC EDGAR filing | 106 | 100.0 |
| board_member_of | 595 | SEC EDGAR filing | 590 | 99.2 |
| quoted | 369 | public X post | 354 | 95.9 |
| mentioned | 1241 | public X post | 922 | 74.3 |
| worked_at | 270 | public X profile link | 153 | 56.7 |
| works_at | 709 | SEC EDGAR filing | 379 | 53.5 |
| invested_in | 188 | Y Combinator Top Companies list | 100 | 53.2 |
| acquired | 2 | official website (two-sided) | 1 | 50.0 |
| acquired | 2 | SEC EDGAR filing | 1 | 50.0 |
| built | 92 | curated ontology | 39 | 42.4 |

## 6. High-authority entities with no high-confidence edge

A negation / anti-join over the whole graph: big nodes on the map can look authoritative while every touching edge is below 0.9 confidence. This scans forward edges once and emits both endpoint ids, so it needs no backward CSR.

```cypher
MATCH (a:Entity)-[r:LINK]->(b:Entity)
WHERE r.confidence >= 0.9
WITH collect(DISTINCT a.id) + collect(DISTINCT b.id) AS strong_ids
MATCH (e:Entity)
WHERE e.pagerank IS NOT NULL AND NOT e.id IN strong_ids
RETURN e.id, e.label, e.kind, e.cluster, round(e.pagerank, 3) AS pagerank
ORDER BY pagerank DESC
LIMIT 12
```

*Rows: 12 · wall time: 10.4 ms*

| e.id | e.label | e.kind | e.cluster | pagerank |
| --- | --- | --- | --- | --- |
| org:informatica_and_hitachi_vantara | Informatica and Hitachi Vantara | company | c5 | 0.944 |
| org:softbank_group_corp | SoftBank Group Corp | company | c10 | 0.933 |
| org:bair | BAIR | research | c3 | 0.921 |
| model:gpt_3_5 | Gpt-3.5 | model | c3 | 0.919 |
| org:polymarket | Polymarket | company | c0 | 0.911 |
| person:keshav_lohiaaa | Keshav Lohia | person | c3 | 0.905 |
| org:getcontextdev | Context.dev | company | c2 | 0.873 |
| org:zscaler_by_crowdstrike | Zscaler by CrowdStrike | company | c2 | 0.87 |
| project:brandvoice | BrandVoice | project | c6 | 0.863 |
| project:lerobot | LeRobot | project | c5 | 0.847 |
| person:miaai_lab | Mia | person | c5 | 0.847 |
| org:spc | South Park Commons | vc | c1 | 0.84 |

## 7. Re-scored 'hidden gems' from the six score dimensions

Viz exposes the precomputed pagerank and size; it cannot recompute the documented composite score with a minimum-measured-dims rule and rank under-indexed entities.

```cypher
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
```

*Rows: 12 · wall time: 20.4 ms*

| e.id | e.label | e.kind | e.cluster | composite | pagerank | dims |
| --- | --- | --- | --- | --- | --- | --- |
| person:addyosmani | Addy Osmani | person | c1 | 0.655 | 0.258 | 6 |
| person:matvelloso | Mat Velloso | person | c3 | 0.651 | 0.325 | 6 |
| person:craigweiss | Craig Weiss | person | c3 | 0.646 | 0.277 | 6 |
| person:completeskeptic | Diogo Almeida | person | c3 | 0.645 | 0.277 | 6 |
| person:hilbertspaess | Jacob Coxon | person | c3 | 0.627 | 0.295 | 6 |
| person:patloeber | Patrick Loeber | person | c3 | 0.618 | 0.337 | 6 |
| person:patrickrim | Patrick Rim | person | c3 | 0.598 | 0.337 | 6 |
| person:mishalaskin | Misha Laskin | person | c5 | 0.596 | 0.329 | 6 |
| person:fdavidsont | Francis Davidson | person | c3 | 0.589 | 0.288 | 6 |
| person:kiaraplds | Kiara | person | c10 | 0.583 | 0.313 | 6 |
| person:evanotero | Evan Otero | person | c3 | 0.578 | 0.287 | 6 |
| person:jayair | Jay V | person | c0 | 0.573 | 0.301 | 6 |

## 8a. Co-authorship triangle count

Viz draws the co-authorship graph but cannot count triangles (cliques of three researchers). In this dataset every co_authored edge runs from lower to higher id, so a directed 3-hop pattern counts all undirected triangles without backward storage.

```cypher
MATCH (a:Entity)-[:LINK {type:'co_authored'}]->(b:Entity)
      -[:LINK {type:'co_authored'}]->(c:Entity),
      (a)-[:LINK {type:'co_authored'}]->(c:Entity)
RETURN count(*) AS coauthor_triangles
```

*Rows: 1 · wall time: 5.6 ms*

| coauthor_triangles |
| --- |
| 801 |

## 8b. Most embedded co-authors (triangle participation)

Unwinding each triangle to its members ranks researchers by how many closed triangles they sit in — a clique metric not available as a property or visual cue.

```cypher
MATCH (a:Entity)-[:LINK {type:'co_authored'}]->(b:Entity)
      -[:LINK {type:'co_authored'}]->(c:Entity),
      (a)-[:LINK {type:'co_authored'}]->(c:Entity)
UNWIND [a,b,c] AS x
RETURN x.id AS id, x.label AS label, count(*) AS triangles
ORDER BY triangles DESC, x.id
LIMIT 10
```

*Rows: 10 · wall time: 34.1 ms*

| id | label | triangles |
| --- | --- | --- |
| person:sam_mccandlish | Sam McCandlish | 167 |
| person:ilyasut | Ilya Sutskever | 139 |
| person:darioamodei | Dario Amodei | 125 |
| person:kandouss | Kamal Ndousse | 118 |
| person:evanhub | Evan Hubinger | 109 |
| person:amandaaskell | Amanda Askell | 103 |
| person:catherineols | Catherine Olsson | 92 |
| person:janleike | Jan Leike | 86 |
| person:koraykv | Koray Kavukcuoglu | 86 |
| person:trishume | Tristan Hume | 81 |

## 9a. Cross-cluster brokers

Viz can highlight 'bridge' nodes and clusters, but cannot rank every node by how many distinct clusters it touches. Each stored forward edge is scanned once and expanded to both endpoint views, recovering undirected broker stats without backward storage.

```cypher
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
```

*Rows: 12 · wall time: 58.4 ms*

| id | label | kind | cluster | clusters_touched | cross_cluster_neighbors | avg_confidence |
| --- | --- | --- | --- | --- | --- | --- |
| org:openai | OpenAI | lab | c3 | 8 | 112 | 0.802 |
| org:a16z | Andreessen Horowitz | vc | c6 | 8 | 66 | 0.883 |
| org:sequoia | Sequoia Capital | vc | c5 | 8 | 53 | 0.813 |
| org:nvidia | NVIDIA | company | c5 | 8 | 41 | 0.796 |
| org:lightspeed | Lightspeed | vc | c2 | 8 | 17 | 0.775 |
| model:claude | Claude | model | c3 | 7 | 109 | 0.668 |
| org:anthropic | Anthropic | lab | c3 | 7 | 74 | 0.759 |
| org:microsoft | Microsoft | company | c2 | 7 | 53 | 0.846 |
| org:xai | SpaceXSI (xAI) | lab | c3 | 7 | 52 | 0.806 |
| org:google | Google | company | c3 | 7 | 36 | 0.836 |
| org:y_combinator | Y Combinator | vc | c2 | 7 | 31 | 0.853 |
| project:claude_code | Claude Code | project | c1 | 7 | 24 | 0.7 |

## 9b. Cluster-to-cluster edge matrix (directed)

The aggregate matrix of directed inter-cluster links is a group-by the map itself never displays as numbers.

```cypher
MATCH (a:Entity)-[r:LINK]->(b:Entity)
WHERE a.cluster <> b.cluster
RETURN a.cluster AS from_cluster, b.cluster AS to_cluster,
       count(*) AS edges, round(avg(r.confidence), 3) AS avg_confidence
ORDER BY edges DESC
LIMIT 12
```

*Rows: 12 · wall time: 4.2 ms*

| from_cluster | to_cluster | edges | avg_confidence |
| --- | --- | --- | --- |
| c1 | c3 | 299 | 0.73 |
| c0 | c3 | 167 | 0.717 |
| c2 | c3 | 154 | 0.801 |
| c3 | c2 | 96 | 0.82 |
| c3 | c1 | 82 | 0.79 |
| c6 | c3 | 80 | 0.778 |
| c5 | c3 | 66 | 0.775 |
| c5 | c2 | 63 | 0.821 |
| c6 | c2 | 61 | 0.878 |
| c10 | c3 | 52 | 0.815 |
| c1 | c2 | 49 | 0.803 |
| c3 | c6 | 47 | 0.841 |

## 10. Multi-board directors

Aggregating board_member_of edges finds directors holding multiple seats; the graph shows individual links, not a ranked director-to-board table.

```cypher
MATCH (p:Entity)-[:LINK {type:'board_member_of'}]->(c:Entity)
RETURN p.id, p.label, count(DISTINCT c) AS boards,
       collect(DISTINCT c.label) AS companies
ORDER BY boards DESC, p.label
LIMIT 10
```

*Rows: 10 · wall time: 7.0 ms*

| p.id | p.label | boards | companies |
| --- | --- | --- | --- |
| person:sec-1277620 | Craig H Barratt | 3 | [Astera Labs, IonQ, Intel] |
| person:sec-1629885 | Kelly A Kramer | 3 | [Coinbase, Figma, Snowflake] |
| person:sec-1309507 | Mark D Mclaughlin | 3 | [Snowflake, Rubrik, Qualcomm] |
| person:sec-1453149 | Alex Gorsky | 2 | [Apple, International Business Machines] |
| person:sec-1990997 | Andrew Phillips Reed | 2 | [Figma, Klarna Group] |
| person:sec-1244892 | Ann Mather | 2 | [Netflix, Alphabet Inc.] |
| person:sec-1629898 | Arvind Krishna | 2 | [Northrop Grumman, International Business Machines] |
| person:sec-1559665 | Cristiano R Amon | 2 | [Adobe, Qualcomm] |
| person:sec-1397383 | Dev Ittycheria | 2 | [MongoDB, Datadog] |
| person:elonmusk | Elon Musk | 2 | [OpenAI, Tesla] |
