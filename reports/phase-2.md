# Phase 2 — Ingestion, Chunking and Metadata

## 1. Objective

Phase 2 focused on preparing the existing knowledge documents, defining chunk metadata, comparing two chunking methods, evaluating retrieval performance, and generating the final chunk dataset.

## 2. Input Dataset

The ingestion process used 74 existing knowledge documents.

| Source type | Documents |
|---|---:|
| Gold FAQ | 26 |
| ESTJT News | 20 |
| Currency FAQ | 18 |
| ESTJT Notices | 10 |
| **Total** | **74** |

Existing source data and processing outputs were reused. No new OCR or PDF processing was included in this phase.

## 3. Metadata

The metadata schema is defined in:

`docs/CHUNK_METADATA_SCHEMA.json`

The schema includes document identity, source information, chunk identity, chunking configuration, content type, section information, and optional structural metadata.

Fields without corresponding source information remain null where applicable.

## 4. Chunking Experiment

Two methods were evaluated on the same 74 documents:

- Fixed-size chunking
- Semantic / structure-aware chunking

Configuration:

| Parameter | Value |
|---|---|
| Tokenizer | BAAI/bge-m3 |
| Target size | 500 tokens |
| Maximum size | 500 tokens |
| Configured overlap | 80 tokens |
| Benchmark queries | 30 |

The semantic method is a deterministic heuristic-based implementation, not an LLM-based method.

## 5. Evaluation Results

| Metric | Fixed-size | Semantic |
|---|---:|---:|
| Number of chunks | 122 | 122 |
| Recall@5 | 1.0000 | 1.0000 |
| Recall@10 | 1.0000 | 1.0000 |
| MRR@10 | 0.9333 | 0.9333 |
| Average overlap | 58.33 tokens | 60 tokens |
| Maximum chunk size | 500 | 500 |

Both methods achieved identical retrieval metrics on the current benchmark.

No measurable retrieval advantage was demonstrated for semantic chunking.

## 6. Selected Method

**Fixed-size chunking was selected for the final Knowledge Base output.**

The selection is based on equivalent retrieval performance and the simpler, more reproducible implementation.

The semantic output remains available for experimental comparison.

## 7. Final Outputs

### Documentation

- `docs/INGESTION_PIPELINE.md`
- `docs/CHUNK_METADATA_SCHEMA.json`
- `docs/CHUNKING_EXPERIMENTS.md`

### Processed Data

- `data/processed/chunks.jsonl` — 122 final chunks
- `data/processed/chunks.sample.jsonl` — 10 sample records

### Experimental Data

- `data/processed/chunking_experiments/chunks_fixed_size.jsonl`
- `data/processed/chunking_experiments/chunks_semantic.jsonl`
- `data/benchmark/chunking_retrieval_dataset.json`

## 8. Validation Status

| Validation | Result |
|---|---|
| Input document loading | PASSED |
| Input document count | 74 |
| Fixed-size chunk generation | PASSED |
| Semantic chunk generation | PASSED |
| Maximum chunk size | PASSED |
| Experimental output JSONL parsing | PASSED |
| Same document coverage | PASSED |
| Retrieval benchmark execution | PASSED |
| Final chunk generation | PASSED |
| Final chunk count | 122 |
| Sample generation | PASSED |

## 9. Scope Boundaries

The following activities were not part of Phase 2:

- Rebuilding the Qdrant collection
- Regenerating embeddings
- Integrating the Router with the Python Orchestrator
- New OCR processing
- PDF processing

These activities remain outside the scope of this phase.

## 10. Conclusion

Phase 2 completed the ingestion preparation, metadata definition, chunking comparison, retrieval evaluation, and final chunk dataset generation.

The final Knowledge Base chunk dataset contains 122 chunks generated using the selected Fixed-size method.

The phase deliverables are documented and ready for the next project stage.
