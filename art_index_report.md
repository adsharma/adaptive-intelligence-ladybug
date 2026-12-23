# ART index overhead on `graph_art.lbdb`

Copy made from `graph.lbdb` (forward-only, 573,440 B). Added:

```cypher
CREATE ART INDEX idx_entity_label FOR (e:Entity) ON (e.label);
```

`Entity.label` is the shared display-name property; the indexed values cover
1,991 people, 714 companies and 315 other entities (3,020 rows / 3,013
distinct labels). LadybugDB ART indexes support one property and are not
filtered/partial, so a single `Entity.label` index is the way to index both
person and company names in this single-table schema.

## Storage overhead

| metric | value |
|---|---:|
| source `graph.lbdb` | 573,440 B (560.0 KiB) |
| indexed `graph_art.lbdb` | 675,840 B (660.0 KiB) |
| file growth | **+102,400 B (+17.86%)** |
| ART tree pages | 21 pages / **86,016 B** |
| extra free pages after build | 16,384 B |
| index build time | ~6–10 ms |
| tree bytes per row / per distinct label | **28.48 B / 28.55 B** |
| total file-delta bytes per row | 33.91 B |
| raw UTF-8 bytes of all labels | 42,074 B |

`CALL disk_size_info()` reports `Entity.idx_entity_label:tree` as
`21 pages / 86,016 B`; the remaining 16,384 B of file growth is additional
free-space allocation. `CALL show_indexes()` reports `index_type = ART`,
`property_names = [label]`.

## Lookup performance (median of 200 runs)

| query | no index | ART | speedup |
|---|---:|---:|---:|
| point name (`OpenAI`) | 0.495 ms | 0.234 ms | 2.11× |
| point person (`Elon Musk`) | 0.497 ms | 0.237 ms | 2.09× |
| point company (`Microsoft`) | 0.504 ms | 0.235 ms | 2.14× |
| nonexistent name | 0.481 ms | 0.200 ms | 2.40× |
| `kind + name` filter | 0.587 ms | 0.270 ms | 2.18× |
| range `label >= 'A' AND < 'C'` | 0.763 ms | 0.756 ms | 1.01× |
| prefix `STARTS WITH 'Al'` | 0.679 ms | 0.696 ms | 0.98× |

`EXPLAIN` shows `PRIMARY_KEY_SCAN_NODE_TABLE ... Key: ... Index: ART` for
equality lookups (including `kind + name`), while range/prefix/`IN` queries
still plan as `SCAN_NODE_TABLE`. At this scale (3,020 rows) the table scan is
already sub-millisecond; the ART index gives ~2× lower point-lookup latency for
~100 KiB (+17.9%) on-disk overhead.
