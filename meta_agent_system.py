import json
import os
import sys
import networkx as nx
sys.path.append(os.path.dirname(__file__))
from validation.schema_validator import validate_workflow_json, validate_graph
try:
    from tools import build_tools
except Exception:
    def build_tools():
        return {}
from dataclasses import dataclass
from document_parser import Parser, Parsed
from base_agent import ARes, Conf
from agents.context_analyzer import Context
from agents.structure_extractor import Struct
from agents.intent_detector import Intent
from agents.domain_specialist import Domain
from agents.gap_analyzer import Gap
from agents.relationship_mapper import Rel
from agents.validation_agent import Check

@dataclass
class WRes:
    workflow_json: dict
    confidence_score: float
    agent_results: list
    metadata: dict

class Runner:
    def __init__(self):
        self.p = Parser()
        self.tools = build_tools()
        self.ag = {
            'context': Context(),
            'structure': Struct(),
            'intent': Intent(),
            'domain': Domain(),
            'gap': Gap(),
            'relationship': Rel(),
            'validation': Check()
        }
        self.n = int(os.getenv('REFLECTION_ITERATIONS', '2'))

    def go(self, txt: str) -> WRes:
        pd = self.p.parse_document(txt)
        ar = {}
        dd = {
            'chunks': [{'text': c.text, 'content_type': c.content_type.value, 'confidence': c.confidence, 'metadata': c.metadata, 'relationships': c.relationships} for c in pd.chunks],
            'metadata': pd.metadata,
            'structure': pd.structure
        }
        for n, a in self.ag.items():
            oa = {k: {'findings': v.findings, 'confidence': getattr(v.confidence, 'value', str(v.confidence)), 'reasoning': v.reasoning, 'suggestions': v.suggestions, 'metadata': v.metadata} for k, v in ar.items()}
            cx = {'other_agents': oa, 'document_data': dd, 'document_text': txt, 'tools': self.tools}
            r = a.process_with_reflection(dd, context=cx, max_iterations=self.n)
            ar[n] = r
        g = self.mk_g(ar)
        c = self.mk_c(ar)
        wj = self.mk_w(pd, ar, g, c)
        ok, errs = validate_workflow_json(wj)
        gcheck = validate_graph(wj)
        wj.setdefault('validation_mechanisms', {})
        wj['validation_mechanisms']['schema_validation'] = ok
        wj['validation_mechanisms']['schema_errors'] = errs
        wj['validation_mechanisms']['graph_checks'] = gcheck
        return WRes(workflow_json=wj, confidence_score=c, agent_results=list(ar.values()), metadata={'reflection_iterations': self.n, 'schema_ok': ok})

    def mk_g(self, ar: dict) -> nx.DiGraph:
        G = nx.DiGraph()
        ctx = ar.get('context')
        if ctx:
            ca = ctx.findings.get('context_analysis', {})
            G.add_node('system_purpose', **ca)
        # Phases
        G.add_node('phase_ideation', name='Ideation')
        G.add_node('phase_review_approval', name='Review & Approval')
        G.add_edge('system_purpose', 'phase_ideation', relationship='phase')
        st = ar.get('structure')
        if st:
            sec = st.findings.get('sections', {})
            sections = sec.get('sections', []) if isinstance(sec, dict) else (sec if isinstance(sec, list) else [])
            for i, s in enumerate(sections):
                if isinstance(s, dict):
                    G.add_node(f'section_{i}', **s)
                else:
                    G.add_node(f'section_{i}', name=str(s))
            info = st.findings.get('information_flow', {})
            flow = info.get('dependencies', []) if isinstance(info, dict) else (info if isinstance(info, list) else [])
            for dep in flow:
                if isinstance(dep, dict):
                    G.add_edge(dep.get('from', f'section_{0}'), dep.get('to', f'section_{1}'), relationship='depends_on')
        rel = ar.get('relationship')
        if rel:
            for r in rel.findings.get('relationships', []):
                if isinstance(r, dict):
                    G.add_edge(r.get('source', 'unknown'), r.get('target', 'unknown'), relationship=r.get('type', 'association'))
        it = ar.get('intent')
        if it:
            ga = it.findings.get('goals_analysis', {})
            prim = ga.get('primary_goals', [])
            for i, g in enumerate(prim):
                nid = f'goal_{i}'
                if isinstance(g, dict):
                    G.add_node(nid, **g)
                    deps = g.get('dependencies', [])
                    if deps:
                        pgid = f'parallel_{nid}'
                        G.add_node(pgid, kind='parallel_group')
                        for d in deps:
                            if not G.has_node(d):
                                G.add_node(d, name=str(d), kind='task')
                            G.add_edge('phase_ideation', d, relationship='parallel')
                            G.add_edge(d, pgid, relationship='parallel')
                        G.add_edge(pgid, nid, relationship='supports')
                    else:
                        G.add_edge('phase_ideation', nid, relationship='phase')
                else:
                    G.add_node(nid, name=str(g))
                G.add_edge(nid, 'phase_review_approval', relationship='review_gate')
                G.add_node(f'{nid}_revise', name='Revise Goal')
                G.add_edge('phase_review_approval', nid, relationship='branch', condition='approved==true')
                G.add_edge('phase_review_approval', f'{nid}_revise', relationship='branch', condition='approved==false')
            # KPIs early
            sc = ga.get('success_criteria', [])
            for i, s in enumerate(sc):
                metric = s.get('metric') if isinstance(s, dict) else str(s)
                kid = f'kpi_{i}'
                G.add_node(kid, name=metric, kind='kpi')
                deps = s.get('dependency', []) if isinstance(s, dict) else []
                for d in deps:
                    if not G.has_node(d):
                        G.add_node(d, name=str(d), kind='task')
                    G.add_edge(kid, d, relationship='kpi')
        val = ar.get('validation')
        if val and val.findings.get('validation_report', {}).get('overall_status') == 'valid':
            G.add_edge('validation', 'workflow_output', relationship='validation_passed')
        return G

    def mk_w(self, pd: Parsed, ar: dict, G: nx.DiGraph, c: float) -> dict:
        wm_type = pd.metadata.get('detected_workflow_type', 'data_processing')
        agents_def = {}
        for name, res in ar.items():
            agents_def[name] = {
                'name': name,
                'purpose': name,
                'capabilities': getattr(self.ag[name], 'expertise', []),
                'tools': ['openrouter'],
                'confidence': getattr(res.confidence, 'value', str(res.confidence))
            }
        steps = []
        for u, v, data in G.edges(data=True):
            steps.append({'from': u, 'to': v, 'relationship': data.get('relationship', 'flow')})
        return {
            'workflow_metadata': {
                'version': '2.0',
                'workflow_type': wm_type,
                'agent_architecture': {'total_agents': len(self.ag), 'types': list(self.ag.keys())},
                'compatibility': ['LangGraph', 'CrewAI', 'AutoGen', 'n8n', 'custom'],
                'confidence_score': c,
                'execution_model': {'supports_parallelism': True, 'branching': True, 'phases': ['ideation', 'review_approval']}
            },
            'input_analysis': {
                'document_structure': pd.structure,
                'document_metadata': pd.metadata,
                'chunk_analysis': {'total_chunks': len(pd.chunks), 'average_confidence': sum([c.confidence for c in pd.chunks]) / max(1, len(pd.chunks))}
            },
            'agent_definitions': agents_def,
            'agent_findings': {name: res.findings for name, res in ar.items()},
            'workflow_graph': {'nodes': list(G.nodes()), 'edges': steps},
            'deployment': {'frameworks': ['LangGraph', 'CrewAI', 'AutoGen', 'n8n'], 'config': {'routing': 'confidence_weighted', 'validation': True}},
            'validation_mechanisms': {'schema_validation': True, 'report': ar.get('validation', ARes('v', {}, Conf.LOW, '', [], {})).findings},
            'output_spec': {'name': 'GeneratedWorkflow', 'inputs': ['document_text'], 'outputs': ['workflow_json']}
        }

    def mk_c(self, ar: dict) -> float:
        mapping = {'high': 1.0, 'medium': 0.7, 'low': 0.4, 'uncertain': 0.2}
        scores = []
        for r in ar.values():
            try:
                level = r.confidence.value if hasattr(r.confidence, 'value') else str(r.confidence)
                scores.append(mapping.get(level, 0.2))
            except Exception:
                scores.append(0.2)
        return sum(scores) / len(scores) if scores else 0.0

    def mk_human_report(self, wj: dict) -> str:
        wm = wj.get('workflow_metadata', {})
        ia = wj.get('input_analysis', {})
        vd = wj.get('validation_mechanisms', {})
        g = vd.get('graph_checks', {})
        rep = vd.get('report', {})
        agents_def = wj.get('agent_definitions', {})
        ca = ia.get('chunk_analysis', {})
        lines = []
        lines.append('Workflow Report')
        lines.append(f"Type: {wm.get('workflow_type')}")
        cs = wm.get('confidence_score')
        lines.append(f"Confidence: {cs:.2f}" if isinstance(cs, (int, float)) else f"Confidence: {cs}")
        ac = ca.get('average_confidence')
        tc = ca.get('total_chunks', 0)
        lines.append(f"Chunks: {tc} Avg confidence: {ac:.2f}" if isinstance(ac, (int, float)) else f"Chunks: {tc}")
        # Execution model
        em = wm.get('execution_model', {})
        lines.append(f"Execution: parallelism={em.get('supports_parallelism')} branching={em.get('branching')} phases={','.join(em.get('phases',[]))}")
        # KPIs
        kpis = ia.get('kpis', [])
        if kpis:
            lines.append(f"KPIs: {len(kpis)}")
            for k in kpis[:5]:
                lines.append(f"  - {k}")
        lines.append(f"Graph: nodes={g.get('node_count',0)} edges={g.get('edge_count',0)} cycles={g.get('has_cycles',False)} dangling={len(g.get('dangling_edges',[]))}")
        lines.append(f"Schema valid: {vd.get('schema_validation')}")
        vr = rep.get('validation_report', {})
        lines.append(f"Checks: passed={vr.get('passed_checks',0)}/{vr.get('total_checks',0)} failed={vr.get('failed_checks',0)}")
        vals = rep.get('validation_results', [])
        for x in vals[:10]:
            lines.append(f"- {x.get('rule_id')}: {'pass' if x.get('passed') else 'fail'} {x.get('message')}")
        recs = rep.get('recommendations', [])
        if recs:
            lines.append('Recommendations:')
            for r in recs[:10]:
                lines.append(f"- {r}")
        if agents_def:
            lines.append('Agents:')
            for name, ad in agents_def.items():
                lines.append(f"- {name}: confidence={ad.get('confidence')}")
        return '\n'.join(lines)

if __name__ == "__main__":
    import sys
    input_path = sys.argv[1] if len(sys.argv) > 1 else None
    if not input_path:
        print("Usage: python meta_agent_system.py <input_file>")
        raise SystemExit(1)
    with open(input_path, 'r', encoding='utf-8') as f:
        text = f.read()
    system = Runner()
    result = system.go(text)
    with open('generated_workflow.json', 'w', encoding='utf-8') as f:
        json.dump(result.workflow_json, f, indent=2)
    print(f"type={result.workflow_json.get('workflow_metadata', {}).get('workflow_type')} confidence={result.confidence_score:.2f}")