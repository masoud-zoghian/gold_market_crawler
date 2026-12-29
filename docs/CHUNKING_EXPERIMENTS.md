# Chunking Experiments

## 1. Objective

This experiment compares two chunking methods using the same set of source documents and the same retrieval benchmark:

- Fixed-size chunking
- Semantic / structure-aware chunking

The objective is to evaluate retrieval performance, chunk size distribution, structural preservation, and overlap.

## 2. Dataset

Both methods were applied to the same dataset.

| Source type | Documents |
|---|---:|
| Gold FAQ | 26 |
| ESTJT News | 20 |
| Currency FAQ | 18 |
| ESTJT Notices | 10 |
| **Total** | **74** |

Both methods processed all 74 documents.

## 3. Configuration

| Parameter | Value |
|---|---|
| Tokenizer | BAAI/bge-m3 |
| Target chunk size | 500 tokens |
| Maximum chunk size | 500 tokens |
| Configured overlap | 80 tokens |
| Retrieval benchmark queries | 30 |
| Retrieval embedding model | BAAI/bge-m3 |

The same tokenizer, source documents, and retrieval evaluation procedure were used for both methods.

## 4. Chunking Methods

### 4.1 Fixed-size

Documents are divided into token-based chunks using a fixed maximum size and configured overlap.

### 4.2 Semantic / Structure-aware

This method uses deterministic structural and text-based heuristics to identify content blocks and group them into chunks.

It is not an LLM-based semantic chunker. It uses rule-based processing, with size limits and fallback splitting for oversized blocks.

## 5. Retrieval Evaluation

Retrieval was evaluated using 30 queries across four categories.

| Category | Queries |
|---|---:|
| Currency FAQ | 7 |
| Gold FAQ | 8 |
| News | 8 |
| Notices | 7 |
| **Total** | **30** |

The evaluation uses document-level retrieval: the maximum similarity score among a document's chunks represents that document's retrieval score.

### Overall Results

| Metric | Fixed-size | Semantic |
|---|---:|---:|
| Recall@5 | 1.0000 | 1.0000 |
| Recall@10 | 1.0000 | 1.0000 |
| MRR@10 | 0.9333 | 0.9333 |
| Total chunks | 122 | 122 |

### MRR by Category

| Category | Fixed-size | Semantic |
|---|---:|---:|
| Currency FAQ | 0.7857 | 0.7857 |
| Gold FAQ | 1.0000 | 1.0000 |
| News | 0.9375 | 0.9375 |
| Notices | 1.0000 | 1.0000 |

No retrieval performance difference was observed between the two methods on this benchmark.

## 6. Chunk Structure Analysis

### General Statistics

| Metric | Fixed-size | Semantic |
|---|---:|---:|
| Documents | 74 | 74 |
| Chunks | 122 | 122 |
| Average token count | 343.96 | 343.96 |
| Maximum token count | 500 | 500 |
| Minimum token count | 48 | 48 |

### Chunk Size Distribution

| Token range | Fixed-size | Semantic |
|---|---:|---:|
| 1–128 | 6 | 6 |
| 129–256 | 40 | 40 |
| 257–384 | 19 | 18 |
| 385–500 | 57 | 58 |

### Actual Overlap

| Metric | Fixed-size | Semantic |
|---|---:|---:|
| Average overlap | 58.33 tokens | 60 tokens |
| Maximum overlap | 80 tokens | 80 tokens |
| Adjacent chunk pairs | 48 | 48 |
| Overlap rate | 0.7292 | 0.7500 |

The measured overlap is based on the actual shared content between adjacent chunks. It may differ from the configured overlap because of chunk boundaries and content structure.

## 7. Structural Preservation

The structure analysis did not identify Markdown table markers in either output.

No non-empty `heading_path` or `section_title` values were observed in the generated chunks.

These results describe the structure present in the processed dataset. They do not, by themselves, indicate a chunking failure: the source documents may not contain the corresponding structural elements in a detectable form.

## 8. Decision

Fixed-size chunking was selected for the final Knowledge Base output.

Reasons:

1. Both methods achieved identical retrieval results on the current benchmark.
2. Both generated 122 chunks from the same 74 documents.
3. No measurable retrieval advantage was demonstrated for the semantic method.
4. Fixed-size chunking is simpler and more reproducible for the current dataset.

The semantic output is retained as an experimental comparison.

## 9. Limitations

- The retrieval benchmark contains 30 queries and may not represent all future user queries.
- Results apply to the current dataset, embedding model, and evaluation procedure.
- The semantic method is deterministic and structure-aware; it does not use an LLM.
- The experiment does not evaluate answer generation quality.

## 10. Output Files

Experimental outputs:

- `data/processed/chunking_experiments/chunks_fixed_size.jsonl`
- `data/processed/chunking_experiments/chunks_semantic.jsonl`

Retrieval benchmark:

- `data/benchmark/chunking_retrieval_dataset.json`

Final selected output:

- `data/processed/chunks.jsonl`
- `data/processed/chunks.sample.jsonl`

