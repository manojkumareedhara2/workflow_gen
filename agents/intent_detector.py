import json
from typing import Dict, Any
from base_agent import Base, ARes, Conf

class Intent(Base):
    def __init__(self):
        super().__init__("IntentDetector")
        self.expertise = ["goal_extraction", "motivation_analysis", "intent_classification"]
    
    def analyze(self, document_data: Dict[str, Any], context: Dict[str, Any] = None) -> ARes:
        if context is None:
            context = {}
        chunks = document_data.get('chunks', [])
        full_text = " ".join([chunk.get('text', '') for chunk in chunks])
        goals_prompt = f"""
        Extract goals and intents from this agent system document:
        Document: "{full_text[:3500]}"
        Return JSON with primary_goals, secondary_goals, business_goals, technical_goals, user_goals, system_goals, success_criteria.
        For each goal item, include a "dependencies" array of strings if any.
        """
        goals_result = self._call_ai(goals_prompt, max_tokens=1200)
        try:
            goals_analysis = json.loads(goals_result.strip())
        except:
            goals_analysis = {"primary_goals": [], "secondary_goals": [], "business_goals": [], "technical_goals": [], "user_goals": [], "system_goals": [], "success_criteria": []}
        reasoning = "intent_analysis"
        findings = {"goals_analysis": goals_analysis}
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