# Phase 5 - MCP Integration

## Overview

Phase 5 integrates external tools through adapters and a central Orchestrator.
The shared ToolResponse contract is used to standardize tool results.

## Integrations

### ArzDigital
- Live price source: ArzDigital API.
- Adapter: `phase-5/integrations/arz_digital_adapter.py`.
- Operations: `refresh_rates`, `get_cached_rates`.
- Supports optional asset groups: gold, coin, currency.
- API credentials must not be written to trace output.

### Divar MCP
- Adapter: `phase-5/integrations/divar_adapter.py`.
- Operation: `search_ads`.
- Inputs: query and optional max_results.
- Results are normalized and personal information is redacted.

### Gmail MCP
- Adapter: `phase-5/integrations/gmail_draft_adapter.py`.
- Operation: `create_draft` only.
- Requires explicit confirmation.
- Sending email is not permitted by this integration.
- Success message: `Draft created; not sent.`

### Financial calculations
- Module: `phase-5/tools/financial_calculations.py`.
- Operations:
  - calculate_gold_value
  - calculate_coin_intrinsic_value
  - calculate_coin_premium
  - calculate_percentage_change
  - calculate_profit_loss
  - convert_mass
- Uses Decimal-based arithmetic and input validation.

## Orchestrator

Entry point: `phase-5/orchestrator/ORCHESTRATOR.py`

Dispatch routes:
- `arzdigital.refresh_rates`
- `arzdigital.get_cached_rates`
- `divar.search_ads`
- `gmail.create_draft`
- `financial.calculate`

## Shared response and trace

The shared response schema is defined in `phase-5/schemas/tool_response.py`.
Trace records are stored in `reports/phase-5/phase-5-tool-traces.jsonl`.

The existing trace file is retained as the project record. It is not rewritten
by this documentation step.

## JSON Schemas

Request and response schemas are stored in `phase-5/schemas/mcp/`:
- rates_request.schema.json
- rates_response.schema.json
- financial_request.schema.json
- financial_response.schema.json
- divar_request.schema.json
- divar_response.schema.json
- gmail_draft_request.schema.json
- gmail_draft_response.schema.json

These schemas document the integration interfaces. They do not replace
runtime validation performed by the adapters and Orchestrator.
