from typing import Dict, List, Any
from dataclasses import dataclass
from base_agent import Base, ARes, Conf
import json

@dataclass
class ValidationRule:
    rule_id: str
    rule_type: str
    description: str
    severity: str
    validator_function: str
    applicable_to: List[str]

@dataclass
class ValidationResult:
    rule_id: str
    passed: bool
    message: str
    details: Dict[str, Any]
    suggestions: List[str]
    severity: str

@dataclass
class ValidationReport:
    total_checks: int
    passed_checks: int
    failed_checks: int
    warnings: int
    errors: List[ValidationResult]
    warnings_list: List[ValidationResult]
    validation_score: float
    overall_status: str

class Check(Base):
    def __init__(self):
        super().__init__("validation_agent")
        self.validation_rules = self._initialize_validation_rules()
    
    def _initialize_validation_rules(self) -> List[ValidationRule]:
        return [
            ValidationRule("STRUCT_001", "structure", "Document must have clear structure", "error", "validate_document_structure", ["document"]),
            ValidationRule("INTENT_001", "content", "Intent must be clearly defined", "error", "validate_intent_clarity", ["intent"]),
            ValidationRule("LOGIC_001", "logic", "No circular dependencies allowed", "error", "validate_no_circular_dependencies", ["relationships"]),
        ]
    
    def analyze(self, document_data: Dict[str, Any], context: Dict[str, Any] = None) -> ARes:
        other = context.get("other_agents", {}) if context else {}
        validation_results = []
        for rule in self.validation_rules:
            res = self._apply_validation_rule(rule, document_data, other)
            validation_results.append(res)
        report = self._generate_validation_report(validation_results)
        recommendations = self._generate_validation_recommendations(report)
        result = {
            "validation_results": [
                {
                    "rule_id": r.rule_id,
                    "passed": r.passed,
                    "message": r.message,
                    "details": r.details,
                    "suggestions": r.suggestions,
                    "severity": r.severity
                } for r in validation_results
            ],
            "validation_report": {
                "total_checks": report.total_checks,
                "passed_checks": report.passed_checks,
                "failed_checks": report.failed_checks,
                "warnings": report.warnings,
                "validation_score": report.validation_score,
                "overall_status": report.overall_status
            },
            "recommendations": recommendations
        }
        confidence = self._calculate_validation_confidence(report)
        return ARes(
            agent_name="validation_agent",
            findings=result,
            confidence=confidence,
            reasoning=f"Validation completed",
            suggestions=recommendations,
            metadata={}
        )
    
    def _apply_validation_rule(self, rule: ValidationRule, document_data: Dict[str, Any], other_agents: Dict[str, Any]) -> ValidationResult:
        try:
            if rule.rule_id == "STRUCT_001":
                struct = document_data.get("structure", {})
                sections_raw = struct.get("sections", {})
                sections = []
                if isinstance(sections_raw, dict):
                    sections = sections_raw.get("sections", [])
                elif isinstance(sections_raw, list):
                    sections = sections_raw
                passed = bool(sections)
                msg = "sections present" if passed else "no sections detected"
                sugg = [] if passed else ["add_sections", "improve_structure_prompt"]
                return ValidationResult(rule_id=rule.rule_id, passed=passed, message=msg, details={"section_count": len(sections)}, suggestions=sugg, severity=rule.severity)
            if rule.rule_id == "INTENT_001":
                intent_raw = other_agents.get("intent", {}).get("findings", {})
                goals_analysis = intent_raw if isinstance(intent_raw, dict) else {}
                prim = goals_analysis.get("primary_goals", [])
                if isinstance(prim, list):
                    prim = [p for p in prim if isinstance(p, dict) or p]
                passed = bool(prim)
                msg = "primary goals present" if passed else "no primary goals"
                sugg = [] if passed else ["clarify_intent", "add_primary_goals"]
                return ValidationResult(rule_id=rule.rule_id, passed=passed, message=msg, details={"primary_goals_count": len(prim)}, suggestions=sugg, severity=rule.severity)
            if rule.rule_id == "LOGIC_001":
                struct_raw = other_agents.get("structure", {}).get("findings", {})
                struct = struct_raw if isinstance(struct_raw, dict) else {}
                info_flow = struct.get("information_flow", {})
                deps = []
                if isinstance(info_flow, dict):
                    deps = info_flow.get("dependencies", [])
                elif isinstance(info_flow, list):
                    deps = info_flow
                # Build a quick graph from dependencies of form {from, to}
                nodes = set()
                edges = []
                for d in deps:
                    if isinstance(d, dict):
                        u = d.get("from")
                        v = d.get("to")
                        if u and v:
                            nodes.add(u); nodes.add(v); edges.append((u, v))
                import networkx as nx
                G = nx.DiGraph()
                for n in nodes:
                    G.add_node(n)
                for u, v in edges:
                    G.add_edge(u, v)
                cycles = list(nx.simple_cycles(G))
                passed = len(cycles) == 0
                msg = "no cycles" if passed else "circular dependencies found"
                sugg = [] if passed else ["break_cycles", "review_information_flow"]
                return ValidationResult(rule_id=rule.rule_id, passed=passed, message=msg, details={"cycles": cycles}, suggestions=sugg, severity=rule.severity)
            return ValidationResult(rule_id=rule.rule_id, passed=True, message="ok", details={}, suggestions=[], severity=rule.severity)
        except Exception as e:
            return ValidationResult(rule_id=rule.rule_id, passed=False, message=str(e), details={}, suggestions=["fix_validation_error"], severity=rule.severity)
    
    def _generate_validation_report(self, results: List[ValidationResult]) -> ValidationReport:
        total = len(results)
        passed = sum(1 for r in results if r.passed)
        failed = total - passed
        warnings = sum(1 for r in results if r.severity == "warning")
        score = passed / total if total else 0.0
        status = "valid" if failed == 0 else "invalid"
        return ValidationReport(total_checks=total, passed_checks=passed, failed_checks=failed, warnings=warnings, errors=[], warnings_list=[], validation_score=score, overall_status=status)
    
    def _generate_validation_recommendations(self, report: ValidationReport) -> List[str]:
        return ["improve_structure", "clarify_intent"]
    
    def _calculate_validation_confidence(self, report: ValidationReport) -> Conf:
        if report.validation_score >= 0.8:
            return Conf.HIGH
        if report.validation_score >= 0.6:
            return Conf.MEDIUM
        if report.validation_score >= 0.4:
            return Conf.LOW
        return Conf.UNCERTAIN