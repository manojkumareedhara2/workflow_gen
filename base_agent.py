import json
try:
    from openai import OpenAI
except Exception as _e:
    OpenAI = None
import os
from dotenv import load_dotenv
from abc import ABC, abstractmethod
from typing import Dict, Any, List, Optional
from dataclasses import dataclass
from enum import Enum

class Conf(Enum):
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"
    UNCERTAIN = "uncertain"

@dataclass
class ARes:
    agent_name: str
    findings: Dict[str, Any]
    confidence: Conf
    reasoning: str
    suggestions: List[str]
    metadata: Dict[str, Any]

class Base(ABC):
    def __init__(self, name: str):
        load_dotenv()
        self.name = name
        self.api_key = os.getenv('OPENROUTER_API_KEY')
        self.base_url = "https://openrouter.ai/api/v1"
        self.memory = []
        self.confidence_threshold = 0.7
        self._client = None
        self.use_remote_confidence = False
    
    def _get_client(self):
        if OpenAI is None:
            raise Exception("OpenAI SDK not available. Install: pip install openai")
        if self._client is None:
            self._client = OpenAI(base_url=self.base_url, api_key=self.api_key)
        return self._client

    def _call_ai(self, prompt: str, max_tokens: int = 2000, temperature: float = 0.3) -> str:
        client = self._get_client()
        model = "nvidia/nemotron-nano-12b-v2-vl:free"
        resp = client.chat.completions.create(
            model=model,
            messages=[
                {"role": "system", "content": "You are a strict API. Return only valid JSON when asked. Do not add commentary."},
                {"role": "user", "content": prompt}
            ],
            max_tokens=max_tokens,
            temperature=temperature,
            extra_body={"reasoning": {"enabled": True}}
        )
        if not resp.choices or not getattr(resp.choices[0], "message", None):
            raise Exception("Model returned no choices")
        return resp.choices[0].message.content
    
    def _get_basic_response(self, prompt: str) -> str:
        raise Exception("Basic fallback disabled")
    
    def _assess_confidence(self, findings: Dict[str, Any], reasoning: str) -> Conf:
        if not self.use_remote_confidence:
            try:
                score = 1.0 if findings and reasoning else 0.2
                if score >= 0.8:
                    return Conf.HIGH
                if score >= 0.6:
                    return Conf.MEDIUM
                if score >= 0.4:
                    return Conf.LOW
                return Conf.UNCERTAIN
            except Exception:
                return Conf.UNCERTAIN
        prompt = (
            "Assess the confidence level of these findings:\n"
            + "Findings: " + json.dumps(findings) + "\n"
            + "Reasoning: " + str(reasoning) + "\n"
            + "Return only: high|medium|low|uncertain"
        )
        result = self._call_ai(prompt, max_tokens=50).strip().lower()
        if result == 'high':
            return Conf.HIGH
        if result == 'medium':
            return Conf.MEDIUM
        if result == 'low':
            return Conf.LOW
        return Conf.UNCERTAIN
    
    def _generate_suggestions(self, findings: Dict[str, Any], context: Dict[str, Any]) -> List[str]:
        try:
            ctx_serializable = {k: v for k, v in (context or {}).items() if k != 'tools'}
            ctx_json = json.dumps(ctx_serializable, indent=2)
        except Exception:
            ctx_json = "{}"
        prompt = f"""
        Based on these findings and context, generate actionable suggestions:
        
        Findings: {json.dumps(findings, indent=2)}
        Context: {ctx_json}
        
        Return JSON array of 3-5 specific, actionable suggestions.
        Focus on improvements, clarifications, or next steps.
        """
        result = self._call_ai(prompt, max_tokens=500)
        try:
            return json.loads(result.strip())
        except:
            return ["Further analysis needed"]
    
    def _reflect_on_findings(self, findings: Dict[str, Any], previous_attempts: List[Dict[str, Any]]) -> Dict[str, Any]:
        prompt = f"""
        Reflect on these findings and suggest improvements:
        
        Current Findings: {json.dumps(findings, indent=2)}
        Previous Attempts: {json.dumps(previous_attempts, indent=2)}
        
        Consider:
        - What patterns do you see?
        - What might be missing?
        - How could the analysis be improved?
        - Are there contradictions to resolve?
        
        Return JSON with: reflection, improvements_needed, next_steps
        """
        result = self._call_ai(prompt, max_tokens=1000)
        try:
            return json.loads(result.strip())
        except:
            return {"reflection": "Analysis completed", "improvements_needed": [], "next_steps": []}
    
    @abstractmethod
    def analyze(self, document_data: Dict[str, Any], context: Optional[Dict[str, Any]] = None) -> ARes:
        if context and 'document_data' in context:
            doc_text = self._extract_document_text(context['document_data'])
            if doc_text:
                self.memory.append({'document': doc_text, 'timestamp': 'current'})
        pass
    
    def _extract_document_text(self, document_data: Dict[str, Any]) -> str:
        text_parts = []
        if "chunks" in document_data:
            for chunk in document_data["chunks"]:
                if "text" in chunk:
                    text_parts.append(chunk["text"])
        if "parsed_doc" in document_data:
            parsed = document_data["parsed_doc"]
            if hasattr(parsed, 'chunks'):
                for c in parsed.chunks:
                    text_parts.append(getattr(c, 'text', ''))
        return " ".join(text_parts)
    
    def process_with_reflection(self, document_data: Dict[str, Any], context: Dict[str, Any] = None, max_iterations: int = 3) -> ARes:
        if context is None:
            context = {}
        previous_attempts = []
        best_result = None
        best_confidence = Conf.UNCERTAIN
        for iteration in range(max_iterations):
            result = self.analyze(document_data, context)
            previous_attempts.append({
                "iteration": iteration,
                "findings": result.findings,
                "confidence": result.confidence.value,
                "reasoning": result.reasoning
            })
            confidence_scores = {Conf.HIGH: 3, Conf.MEDIUM: 2, Conf.LOW: 1, Conf.UNCERTAIN: 0}
            current_score = confidence_scores.get(result.confidence, 0)
            best_score = confidence_scores.get(best_confidence, 0)
            if current_score > best_score:
                best_result = result
                best_confidence = result.confidence
            if result.confidence == Conf.HIGH:
                break
            if iteration < max_iterations - 1:
                reflection = self._reflect_on_findings(result.findings, previous_attempts)
                context[f"reflection_{iteration}"] = reflection
                if not reflection.get('improvements_needed'):
                    break
        return best_result or result