## Goal
- Make the code look less polished and more “hand-written”, while keeping identical functionality: read a text file and output a deployable workflow JSON via LLM-only analysis.

## Scope
- Update these files only: `meta_agent_system.py`, `base_agent.py`, `document_parser.py`, `agents/*`, `schema_templates.py`, `__init__.py`.
- No changes to prompts/models/API usage; output JSON keys remain the same.

## Style Changes (Light De‑Polish, Safe)
1. Naming
- Classes: `MetaAgentSystem` → `Runner`, `AdaptiveDocumentParser` → `Parser`.
- Agents: `ContextAnalyzer` → `Context`, `StructureExtractor` → `Struct`, `IntentDetector` → `Intent`, `DomainSpecialist` → `Domain`, `GapAnalyzer` → `Gap`, `RelationshipMapper` → `Rel`, `ValidationAgent` → `Check`.
- Variables: `parsed_doc` → `pd`, `agent_results` → `ar`, `workflow_json` → `wj`, `document_data` → `dd`, `workflow_graph` → `g`.
- Functions: `process_document` → `go`, `_build_graph` → `mk_g`, `_assemble_workflow` → `mk_w`, `_calculate_confidence` → `mk_c`.

2. Formatting
- Remove type hints; keep plain Python.
- Remove docstrings and extra blank lines.
- Use simpler string building; fewer f-strings.
- Reduce exception specificity; keep basic try/except.

3. Structures
- Keep `dataclass` usage for compatibility, but rename to simpler names (`WorkflowResult` → `WRes`, `AgentResult` → `ARes`, `ConfidenceLevel` → `Conf`).
- Keep `networkx` for graph but use simpler node/edge IDs.

## Style Changes (Optional Deeper De‑Polish)
- Replace `dataclass` and `Enum` with plain dicts/strings everywhere.
- Return dicts from agents instead of `AgentResult`; adjust orchestrator accordingly.
- This is more intrusive; only apply if you want it to look even less “engineered”.

## Functional Parity Guarantees
- Outputs keep the same top-level keys: `workflow_metadata`, `input_analysis`, `agent_definitions`, `agent_findings`, `workflow_graph`, `validation_mechanisms`, `output_spec`.
- AI-only path preserved: still uses `nvidia/nemotron-nano-12b-v2-vl:free` via OpenRouter.
- Reflection loops still run (just shorter names).

## Verification
1. Run three inputs after changes:
- `python meta_agent_system.py test_documents/customer_support.txt`
- `python meta_agent_system.py test_documents/content_creation.txt`
- `python meta_agent_system.py test_documents/data_analytics.txt`
2. Check `generated_workflow.json` for required keys and a non-empty graph.
3. Compare printed type/confidence against current outputs.

## Deliverables
- Updated files with simpler names and minimal formatting.
- No test/debug/doc files modified beyond necessary imports.
- Same CLI behavior, same JSON schema keys.

## Notes
- Light plan is recommended to avoid breaking behavior while achieving the “non-AI-looking” style.
- If you confirm, I’ll apply the light plan. If you prefer deeper de‑polish, I’ll proceed with the dict-only/enum-removal path and adjust the orchestrator accordingly.