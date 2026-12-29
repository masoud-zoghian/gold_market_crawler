# Source Register — Gold Market Assistant

**Project:** `gold_market_crawler`  
**Phase:** Phase 0  
**Status:** Initial draft — verify operational details before final approval

## 1. Purpose

This register documents the external and internal data sources used by the project, the data obtained from each source, the collection method, the intended use, and the current validation status.

## 2. Data sources

| ID | Source | Data / content | Collection method | Project use | Current status |
|---|---|---|---|---|---|
| SRC-01 | ArzDigital API (`https://api.arzdigital.com/v1/prices`) | Live prices for gold, coins, and selected currencies | API request using the configured API key and asset slugs | Current market prices; stored in `gold.json`, `coin.json`, and `currency.json` | Validated in project tests; production price source |
| SRC-02 | TGJU — Gold FAQ (`https://www.tgju.org/gold-chart`) | Gold-related FAQ questions and answers | Web scraping | Knowledge Base / RAG | 26 FAQ entries extracted and reviewed |
| SRC-03 | TGJU — Currency FAQ (`https://www.tgju.org/currency`) | Currency-related FAQ questions and answers | Web scraping | Knowledge Base / RAG | 18 FAQ entries included in the current Knowledge Base input |
| SRC-04 | ESTJT — Homepage news (`https://www.estjt.ir/`) | Latest news, including news code and article content | Web scraping | Knowledge Base / RAG | 20 latest news entries extracted; content used in the current Knowledge Base |
| SRC-05 | ESTJT — Notices / circulars | Notice content contained in image files | Image download and vision-based OCR | Knowledge Base / RAG | 10 notice text records included in the current Knowledge Base |
| SRC-06 | ESTJT — Documents (`https://www.estjt.ir/documents/`) | Four PDF documents and their metadata | PDF download; metadata recorded in `documents.json` | Frontend document listing / user access | Download and local-path handling validated; intentionally excluded from the Knowledge Base |
| SRC-07 | Qdrant local collection (`gold_market_knowledge`) | Vector embeddings and chunk payloads generated from approved Knowledge Base documents | Local Qdrant client; embedding model `BAAI/bge-m3` | Semantic retrieval for RAG | 122 points stored and count/dimension checks passed |

## 3. Source details and boundaries

### 3.1 ArzDigital API

- **Role:** Authoritative operational source for live prices in the current implementation.
- **Assets:** 3 gold-related assets, 5 coin assets, and 6 currency assets.
- **Output files:** `gold.json`, `coin.json`, `currency.json`.
- **History policy:** Keep the latest value and up to 5 historical records.
- **Important boundary:** Direct TGJU price extraction was an experiment, not the selected production source for live prices.

### 3.2 TGJU FAQ content

- **Gold FAQ page:** `https://www.tgju.org/gold-chart`
- **Currency FAQ page:** `https://www.tgju.org/currency`
- **Role:** Explanatory and educational knowledge, not the live-price feed.
- **Current Knowledge Base input:** 26 gold FAQ records and 18 currency FAQ records.

### 3.3 ESTJT news and notices

- **News:** The latest 20 news entries are collected into a single JSON output.
- **Notices:** Image-based notice content is converted to text through OCR and used as Knowledge Base input.
- **Role:** Trade-related news, rules, notices, and guidance.

### 3.4 ESTJT PDF documents

- **Page:** `https://www.estjt.ir/documents/`
- **Local storage:** `scrapers/estjt/data_documents/`
- **Metadata output:** `documents.json`
- **Role:** Make the PDF documents available to the frontend.
- **Knowledge Base boundary:** These PDFs are intentionally not loaded into the current Knowledge Base pipeline.

### 3.5 Internal vector store

- **Technology:** Qdrant local
- **Collection:** `gold_market_knowledge`
- **Embedding model:** `BAAI/bge-m3` using FlagEmbedding
- **Current indexed chunks:** 122
- **Role:** Store vectors and source payloads for semantic retrieval. Qdrant is an internal storage/retrieval component, not an external source of original information.

## 4. Knowledge Base composition

Current indexed input composition:

| Source type | Documents / records | Chunks |
|---|---:|---:|
| ESTJT news | 20 | 50 |
| ESTJT OCR notices | 10 | 11 |
| TGJU gold FAQ | 26 | 36 |
| TGJU currency FAQ | 18 | 25 |
| **Total** | **74** | **122** |

The four source types above are the current Knowledge Base content. ESTJT PDF documents are excluded.

## 5. Integrations awaiting verification

The project plan also includes MCP integrations for:

| Integration | Intended role | Phase 0 status |
|---|---|---|
| Divar MCP | Access to the project's intended Divar-related capabilities | Not yet verified in this register |
| Gmail MCP | Access to the project's intended Gmail-related capabilities | Not yet verified in this register |

Record the exact connected tool/server name, available operations, permissions, a successful test, and any limitations after testing. Do not mark an integration as validated merely because it is configured or visible.

## 6. Items to confirm before final approval

- [ ] Record the exact API endpoint parameters and the configured update schedule once the 15-minute scheduler is implemented.
- [ ] Record the exact output paths for each TGJU and ESTJT scraper JSON file.
- [ ] Confirm whether the source pages expose pagination or historical coverage beyond the currently collected entries.
- [ ] Test Divar MCP and record the exact successful operation and result.
- [ ] Test Gmail MCP and record the exact successful operation and result.
- [ ] Add retrieval/update frequency and failure-handling policy for each source when finalized.

## 7. Validation summary

- ArzDigital live-price API: validated in project tests and selected as the production price source.
- TGJU gold and currency FAQs: extraction completed and records reviewed.
- ESTJT news: latest 20 entries extracted and checked.
- ESTJT OCR notices: 10 records are included in the current Knowledge Base input.
- ESTJT PDF documents: all four local files and relative-path handling were validated; PDFs are frontend resources only.
- Knowledge Base: 74 source records produced 122 chunks.
- Qdrant: 122 points stored with 1024-dimensional vectors.
- Retrieval: five initial semantic retrieval tests completed successfully; the separate retrieval report was generated.

---

**Document status:** Draft. Update this register when source behavior, collection frequency, output paths, or integration status changes.
