---
title: Hikma
emoji: 📚
colorFrom: green
colorTo: yellow
sdk: docker
app_port: 7860
pinned: false
short_description: Hybrid library search with BM25, MiniLM and RRF
---

# Hikma

Search a small digital library by its words and by its meaning. Keyword search
(BM25 with a typo fallback) and semantic search (all-MiniLM-L6-v2 embeddings in
Qdrant) run side by side and are merged with Reciprocal Rank Fusion.

- **Search**: switch between Hybrid, Keyword and Semantic, filter by shelf and year,
  and open "Why this result" to see the ranks and the fused score.
- **Compare**: the three methods in columns for one query.
- **Evaluation**: hit@3 and MRR for 24 test queries.

The library opens about 20 seconds after the Space starts. The REST API is at
`/api`, with interactive docs at `/api/docs`.
