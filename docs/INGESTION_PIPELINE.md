# Ingestion Pipeline

## 1. Purpose

This document describes the ingestion and preparation pipeline used to produce the knowledge-base chunks for the Gold Market Crawler project.

The pipeline prepares existing textual knowledge documents, preserves their source information, applies chunking, and produces structured JSONL outputs.

## 2. Input Dataset

The ingestion pipeline uses:

`data/processed/knowledge_documents.jsonl`

Dataset summary:

| Source type | Documents |
|---|---:|
| TGJU Gold FAQ | 26 |
| ESTJT News | 20 |
| TGJU Currency FAQ | 18 |
| ESTJT OCR Notices | 10 |
| **Total** | **74** |

The dataset contains 74 documents.

## 3. Data Preparation

The existing knowledge documents are used as the input dataset.

The preparation process includes:
- Loading JSONL records.
- Checking JSON parsing.
- Preserving document identifiers and source information.
- Checking required document fields.
- Preparing records for chunking.

Previously extracted notice text is reused as existing input data.

## 4. Chunking Configuration

The selected production chunking method is Fixed-size.

| Parameter | Value |
|---|---:|
| Tokenizer | BAAI/bge-m3 |
| Target tokens | 500 |
| Maximum tokens | 500 |
| Overlap tokens | 80 |

The tokenizer is used to measure chunk sizes and enforce the maximum token limit.

## 5. Chunking Methods

Two methods were evaluated:

### Fixed-size

Documents are divided into token-based chunks with a configured overlap.

### Semantic

A deterministic structure-aware heuristic groups text blocks and applies size limits and fallback splitting.

The semantic implementation is not an LLM-based chunker.

Both methods were evaluated on the same 74-document dataset.

## 6. Metadata

Each chunk contains document identifiers, source information, chunk position, token count, chunking configuration, content type, and additional metadata fields.

The metadata structure is defined in:

`docs/CHUNK_METADATA_SCHEMA.json`

## 7. Final Output

The selected Fixed-size output is stored in:

- `data/processed/chunks.jsonl`
- `data/processed/chunks.sample.jsonl`

The full output contains 122 chunks. The sample contains 10 records for inspection.

## 8. Pipeline Validation

The recorded experiment confirmed:

- 74 input documents loaded.
- 122 Fixed-size chunks generated.
- Maximum token count did not exceed 500.
- Chunk validation passed.
- The final output was copied from the validated Fixed-size experiment.

## 9. Downstream Scope

The final chunks are prepared for subsequent knowledge-base processing.

This phase does not rebuild the existing vector database, regenerate embeddings, or integrate the routing component.
