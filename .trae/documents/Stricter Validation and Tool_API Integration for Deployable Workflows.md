## Goal
Harden the workflow generation with strict validation and add a tools/APIs layer plus a lightweight execution adapter so the produced workflow can run locally or be exported to a framework (e.g., LangGraph).

## Scope
1) Stricter validation at JSON schema and semantic levels. 2) Tools/APIs implementation and injection into agents. 3) Execution adapter to run the generated graph. 4) Tests and CI for reliability.

## Phase 1: Validation Foundations
1. Define JSON Schemas:
- workflow_json schema covering `workflow_metadata`, `input_analysis`, `agent_definitions`, `agent_findings`, `workflow_graph`, `deployment`, `validation_mechanisms`, `output_spec`.
- Per-agent findings schemas (Context, Structure, Intent, Validation, etc.) and chunk schema.
2. Implement schema validation:
- Create `validation/schema_validator.py` using `jsonschema` to validate `workflow_json` and agent outputs.
- Integrate in `Runner.go` to validate before writing `generated_workflow.json` and include failures in `validation_agent` findings.
3. Strengthen `validation_agent` rules:
- Implement real rule functions called by `_apply_validation_rule`:
  - STRUCT_001: sections present and non-empty; `structure.sections.sections` contains >=1.
  - INTENT_001: goals present and non-empty; primary goals must exist.
  - LOGIC_001: no circular dependencies; use `networkx.simple_cycles` on `workflow_graph`.
  - EDGE_002: edges reference known nodes; no dangling `from`/`to`.
  - CONF_003: agent confidences meet threshold; configurable via env (e.g., `CONF_THRESHOLD`).
  - META_004: `workflow_type` detected and valid.
- Return detailed messages, severity, and suggestions; aggregate into `ValidationReport`.
4. Parser output guards:
- Centralize safe JSON parsing with error handling (e.g., `safe_json_loads`) and ensure minimal defaults when the model fails.
- Validate chunk boundaries and enforce numeric indices, monotonic ordering, last boundary equals `len(text)`.

## Phase 2: Tools/APIs Layer
1. Create `tools/` package:
- `base.py`: abstract `Tool` with `name`, `execute(payload, context)`.
- `http.py`: `HttpTool` supporting GET/POST with retry/backoff, timeout, and JSON response.
- `file.py`: `FileTool` for reading/writing files in a controlled sandbox path.
- `vector.py`: `VectorTool` (optional simple in-memory or FAISS-lite using local lists for PoC).
- `llm.py`: `LLMTool` wrapper that reuses the existing OpenAI client for consistent access.
2. Tool configuration and injection:
- Define a registry (e.g., `tools/__init__.py`) that builds tools based on env config.
- Extend agents to declare `required_tools` and accept a `tools: Dict[str, Tool]` parameter on `analyze` or via constructor.
- Update `Runner` to build tools once and pass references via `context` or constructor.

## Phase 3: Execution Adapter
1. Lightweight local executor:
- Build `executor/local_executor.py` that takes `workflow_json` and `tools`, converts `workflow_graph` into a DAG, and executes nodes in topological order.
- Each node maps to an agent action or tool op (for PoC, map to agent `analyze` + optional tool calls from `agent_definitions.tools`).
2. LangGraph adapter (optional next step):
- Construct a LangGraph state, one node per agent, and edges based on `workflow_graph`.
- Provide an exporter that turns `workflow_json` into a LangGraph Python definition.

## Phase 4: Tests and CI
1. Unit tests for validation rules using `test_documents/*` plus synthetic malformed inputs.
2. Schema tests that assert invalid workflows fail with clear error messages.
3. Executor tests on simple graphs with mocked tools (HTTP/file) to ensure deterministic runs.
4. Add a small CI script (pytest) and a sample `pre-commit` config for lint/type checks.

## Phase 5: Operational & Performance Hardening
1. Rate limiting/backoff in `HttpTool` and LLM calls; timeout defaults.
2. Instrumentation for timing counts of remote calls, per-chunk latencies; log structured metrics.
3. Config via `.env`: `REFLECTION_ITERATIONS`, `CONF_THRESHOLD`, `HTTP_TIMEOUT`, `OPENROUTER_API_KEY` etc.

## Implementation Details Tied to Current Code
- Hook schema validation after `mk_w` in `Runner.go` to ensure final JSON conforms before saving.
- Replace `validation_agent._apply_validation_rule` stubs with real logic calling helpers (graph checks via `networkx`, schema checks via `jsonschema`).
- Provide `tools` registry and pass `tools` into agents through `Runner` context (`context['tools']`).
- Add adapter entry point: `python -m executor.local_executor <input_file>` to run the produced workflow as a PoC.

## Deliverables
- New modules: `validation/schema_validator.py`, `executor/local_executor.py`, `tools/*`.
- Updated `validation_agent` with implemented rules and severity handling.
- Integration in `Runner.go` for schema validation and tool injection.
- Tests covering validator rules, schema validation, and executor.

## Acceptance Criteria
- Generated `workflow_json` validates against schema with a passing `ValidationReport` for well-formed inputs.
- Invalid inputs produce failing `ValidationReport` with actionable suggestions.
- Local executor can run a simple workflow end-to-end using mocked tools.
- Clear configuration via env, no secrets logged.

## Next Step
On approval, I’ll implement Phase 1 and Phase 2 first (schemas, rule functions, tools package, and injection), then deliver Phase 3 (local executor) with tests and minimal docs. Would you like me to proceed?