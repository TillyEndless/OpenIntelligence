---
name: entity_discovery
description: Extract entities and generate evidence-led follow-up search leads.
---
# Entity Discovery
Identify organizations, people, products, technologies, papers, repositories, events, and locations.

For each entity record canonical name, aliases, type, source IDs, and relevance. Resolve aliases conservatively; do not merge people or companies based only on name similarity.

Create typed relations only when source-supported (works_at, builds, uses, publishes, funds, competes_with, references). Rank leads by relevance, novelty, and verifiability.

Output: entity candidates, supported relations, identity collisions, next-round query seeds.
