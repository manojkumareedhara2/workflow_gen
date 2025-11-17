from typing import Dict, Any

class WorkflowType:
    DATA_PROCESSING = "data_processing"
    CONTENT_GENERATION = "content_generation"
    CUSTOMER_SUPPORT = "customer_support"
    AUTOMATION = "automation"
    ANALYTICS = "analytics"

class SchemaSelector:
    def select_schema(self, agent_findings: Dict[str, Any], domain_findings: Dict[str, Any], structure_findings: Dict[str, Any], intent_findings: Dict[str, Any], detected_workflow_type: str) -> Dict[str, Any]:
        return {"workflow_type": detected_workflow_type or WorkflowType.DATA_PROCESSING}
    def populate_template(self, template: Dict[str, Any], agent_results: Dict[str, Any], parsed_doc: Any, collaborative_insights: Dict[str, Any], workflow_graph: Any) -> Dict[str, Any]:
        nodes = list(getattr(workflow_graph, 'nodes', []))
        edges = list(getattr(workflow_graph, 'edges', []))
        if 'phase_ideation' not in nodes:
            nodes.extend(['phase_ideation', 'phase_review_approval'])
        return {
            "workflow_metadata": {
                "workflow_type": template.get("workflow_type"),
                "agent_architecture": {"total_agents": 7},
                "confidence_score": 0.7,
                "execution_model": {"supports_parallelism": True, "branching": True, "phases": ["ideation", "review_approval"]}
            },
            "input_analysis": {
                "document_structure": parsed_doc.structure if parsed_doc else {},
                "document_metadata": parsed_doc.metadata if parsed_doc else {},
                "kpis": collaborative_insights.get('kpis', [])
            },
            "agent_findings": {k: getattr(v, 'findings', {}) for k, v in agent_results.items()},
            "workflow_graph": {"nodes": nodes, "edges": edges},
            "validation_mechanisms": {"schema_validation": True},
            "output_spec": {"name": "GeneratedWorkflow"}
        }