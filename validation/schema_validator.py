import json
from typing import Tuple, List, Dict, Any
from jsonschema import Draft202012Validator
import networkx as nx

workflow_schema: Dict[str, Any] = {
    "$schema": "https://json-schema.org/draft/2020-12/schema",
    "type": "object",
    "properties": {
        "workflow_metadata": {
            "type": "object",
            "properties": {
                "version": {"type": "string"},
                "workflow_type": {"type": "string"},
                "agent_architecture": {"type": "object"},
                "compatibility": {"type": "array", "items": {"type": "string"}},
                "confidence_score": {"type": "number"}
            },
            "required": ["version", "workflow_type", "agent_architecture", "compatibility", "confidence_score"]
        },
        "input_analysis": {"type": "object"},
        "agent_definitions": {"type": "object"},
        "agent_findings": {"type": "object"},
        "workflow_graph": {
            "type": "object",
            "properties": {
                "nodes": {"type": "array", "items": {"type": "string"}},
                "edges": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "properties": {
                            "from": {"type": "string"},
                            "to": {"type": "string"},
                            "relationship": {"type": "string"}
                        },
                        "required": ["from", "to"]
                    }
                }
            },
            "required": ["nodes", "edges"]
        },
        "deployment": {"type": "object"},
        "validation_mechanisms": {"type": "object"},
        "output_spec": {"type": "object"}
    },
    "required": ["workflow_metadata", "agent_definitions", "agent_findings", "workflow_graph", "output_spec"]
}

def validate_workflow_json(wj: Dict[str, Any]) -> Tuple[bool, List[str]]:
    validator = Draft202012Validator(workflow_schema)
    errors = sorted(validator.iter_errors(wj), key=lambda e: e.path)
    msgs = [f"{'/'.join([str(p) for p in e.path])}: {e.message}" for e in errors]
    return (len(msgs) == 0, msgs)

def validate_graph(wj: Dict[str, Any]) -> Dict[str, Any]:
    gdef = wj.get("workflow_graph", {})
    nodes = gdef.get("nodes", [])
    edges = gdef.get("edges", [])
    node_set = set(nodes)
    dangling = []
    G = nx.DiGraph()
    for n in nodes:
        G.add_node(n)
    for e in edges:
        u = e.get("from")
        v = e.get("to")
        if u not in node_set or v not in node_set:
            dangling.append({"from": u, "to": v})
        else:
            G.add_edge(u, v)
    cycles = list(nx.simple_cycles(G))
    return {
        "dangling_edges": dangling,
        "has_cycles": len(cycles) > 0,
        "cycles": cycles,
        "node_count": len(nodes),
        "edge_count": len(edges)
    }