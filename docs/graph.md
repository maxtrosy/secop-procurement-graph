# Graph interpretation

Planned bipartite graph: `(:Entity)-[:AWARDED {value, date, contract_id}]->(:Contractor)`. The source has contractor and entity identifiers, but the Neo4j loading job and GDS procedure are not implemented in this initial scaffold.

- Degree identifies entities or contractors with many award links; it does not measure wrongdoing.
- PageRank ranks nodes by connectivity patterns and can favor large, active entities or suppliers.
- Louvain groups densely connected nodes; communities depend on projection, direction and resolution choices.
- Node Similarity can identify contractors linked to overlapping sets of entities; this is shared-award similarity, not evidence of coordination.

Only privacy-scrubbed contractor keys may reach a graph. Co-winner edges should be omitted unless consortium membership is explicitly present and validated.
