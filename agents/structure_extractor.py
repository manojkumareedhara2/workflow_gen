import json
from typing import Dict, Any
from base_agent import Base, ARes, Conf

class Struct(Base):
    def __init__(self):
        super().__init__("StructureExtractor")
        self.expertise = ["pattern_identification", "section_detection", "flow_mapping"]
    
    def analyze(self, document_data: Dict[str, Any], context: Dict[str, Any] = None) -> ARes:
        if context is None:
            context = {}
        chunks = document_data.get('chunks', [])
        full_text = " ".join([chunk.get('text', '') for chunk in chunks])
        prompt = f"""
        Analyze document structure, sections, and information flow.
        
        Document: "{full_text[:3500]}"
        
        Return JSON with sections, patterns, information_flow.
        """
        result = self._call_ai(prompt, max_tokens=1200)
        try:
            analysis = json.loads(result.strip())
        except:
            analysis = {"sections": {"sections": []}, "patterns": {}, "information_flow": {"dependencies": []}}
        reasoning = "structure_analysis"
        findings = analysis
        confidence = self._assess_confidence(findings, reasoning)
        suggestions = self._generate_suggestions(findings, context)
        return ARes(
            agent_name=self.name,
            findings=findings,
            confidence=confidence,
            reasoning=reasoning,
            suggestions=suggestions,
            metadata={}
        )