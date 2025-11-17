import json
from typing import Dict, Any
from base_agent import Base, ARes, Conf

class Context(Base):
    def __init__(self):
        super().__init__("ContextAnalyzer")
        self.expertise = ["high_level_understanding", "context_extraction", "purpose_identification"]
    
    def analyze(self, document_data: Dict[str, Any], context: Dict[str, Any] = None) -> ARes:
        if context is None:
            context = {}
        chunks = document_data.get('chunks', [])
        full_text = " ".join([chunk.get('text', '') for chunk in chunks])
        context_prompt = f"""
        Analyze this agent system document for high-level context and purpose:
        
        Document: "{full_text[:3000]}"
        
        Provide comprehensive analysis including:
        1. Primary purpose of the described system
        2. Target domain/industry
        3. Intended users/audience
        4. Overall complexity level
        5. Key objectives
        6. Success criteria
        7. Business value proposition
        8. Technical scope
        
        Return JSON with detailed analysis.
        """
        context_result = self._call_ai(context_prompt, max_tokens=1500)
        try:
            context_analysis = json.loads(context_result.strip())
        except:
            context_analysis = {
                "primary_purpose": "Unknown agent system",
                "domain": "general",
                "audience": "developers",
                "complexity": "medium",
                "objectives": [],
                "success_criteria": [],
                "business_value": "",
                "technical_scope": {}
            }
        reasoning = "context_analysis"
        suggestions = self._generate_suggestions({"context_analysis": context_analysis}, context)
        confidence = self._assess_confidence({"context_analysis": context_analysis}, reasoning)
        return ARes(
            agent_name=self.name,
            findings={"context_analysis": {"analysis": context_analysis}, "metadata": {}},
            confidence=confidence,
            reasoning=reasoning,
            suggestions=suggestions,
            metadata={}
        )