import json
from typing import List, Dict, Any
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from enum import Enum
import os
from dotenv import load_dotenv
try:
    from openai import OpenAI
except Exception as _e:
    OpenAI = None

load_dotenv()

class CType(Enum):
    REQUIREMENTS = "requirements"
    TOOLS = "tools"
    GOALS = "goals"
    CONSTRAINTS = "constraints"
    WORKFLOW = "workflow"
    AGENTS = "agents"
    UNKNOWN = "unknown"

@dataclass
class Piece:
    text: str
    content_type: CType
    confidence: float
    metadata: Dict[str, Any]
    relationships: List[str]

@dataclass
class Parsed:
    chunks: List[Piece]
    metadata: Dict[str, Any]
    structure: Dict[str, Any]

class Parser:
    def __init__(self):
        self.api_key = os.getenv('OPENROUTER_API_KEY')
        self.base_url = "https://openrouter.ai/api/v1"
        self._client = None
        self._ctype_cache = {}
        self._rel_cache = {}
        self._meta_cache = {}
    
    def _get_client(self):
        if OpenAI is None:
            raise Exception("OpenAI SDK not available. Install: pip install openai")
        if self._client is None:
            self._client = OpenAI(base_url=self.base_url, api_key=self.api_key)
        return self._client

    def _call_ai(self, prompt: str, max_tokens: int = 2000) -> str:
        client = self._get_client()
        model = "nvidia/nemotron-nano-12b-v2-vl:free"
        resp = client.chat.completions.create(
            model=model,
            messages=[
                {"role": "system", "content": "Return only valid JSON. No prose. If an array is requested, return a JSON array only."},
                {"role": "user", "content": prompt}
            ],
            max_tokens=max_tokens,
            temperature=0.3,
            extra_body={"reasoning": {"enabled": True}}
        )
        if not resp.choices or not getattr(resp.choices[0], "message", None):
            raise Exception("Parser model returned no choices")
        return resp.choices[0].message.content
    
    def _call_ai_json(self, prompt: str, max_tokens: int = 2000) -> str:
        client = self._get_client()
        model = "nvidia/nemotron-nano-12b-v2-vl:free"
        resp = client.chat.completions.create(
            model=model,
            messages=[
                {"role": "system", "content": "Return only valid JSON. No prose."},
                {"role": "user", "content": prompt}
            ],
            max_tokens=max_tokens,
            temperature=0.0,
            extra_body={"reasoning": {"enabled": True}}
        )
        if not resp.choices or not getattr(resp.choices[0], "message", None):
            raise Exception("Parser model returned no choices")
        return resp.choices[0].message.content
    
    def analyze_content_type(self, text: str) -> tuple[CType, float]:
        prompt = f"""
        Analyze this text and determine its primary purpose in the context of an agent system description:
        
        Text: "{text}"
        
        Classify as one of: requirements, tools, goals, constraints, workflow, agents, unknown
        Also provide confidence score (0.0-1.0).
        
        Return JSON object: {{"type": "...", "confidence": 0.0}}
        """
        if text in self._ctype_cache:
            return self._ctype_cache[text]
        try:
            result = self._call_ai_json(prompt, max_tokens=150)
            obj = json.loads(result.strip())
            t = str(obj.get('type', 'unknown')).lower()
            c = float(obj.get('confidence', 0.5))
            ct = CType(t) if t in [e.value for e in CType] else CType.UNKNOWN
            self._ctype_cache[text] = (ct, c)
            return self._ctype_cache[text]
        except Exception:
            self._ctype_cache[text] = (CType.UNKNOWN, 0.5)
            return self._ctype_cache[text]
    
    def extract_relationships(self, text: str) -> List[str]:
        prompt = f"""
        Extract key relationships and dependencies from this text:
        
        Text: "{text}"
        
        Return a JSON array of relationship strings like:
        ["tool_X depends_on goal_Y", "agent_A requires tool_B"]
        """
        if text in self._rel_cache:
            return self._rel_cache[text]
        try:
            result = self._call_ai_json(prompt, max_tokens=500)
            try:
                self._rel_cache[text] = json.loads(result.strip())
            except Exception:
                self._rel_cache[text] = []
        except Exception:
            self._rel_cache[text] = []
        return self._rel_cache[text]

    def _extract_metadata_for_chunk(self, chunk_text: str) -> Dict[str, Any]:
        if chunk_text in self._meta_cache:
            return self._meta_cache[chunk_text]
        metadata_prompt = f"""
                Extract key metadata from this text chunk:
                
                Text: "{chunk_text}"
                
                Return JSON with: key_entities, tools, goals, constraints, domain
                """
        try:
            metadata_result = self._call_ai_json(metadata_prompt, max_tokens=500)
            try:
                self._meta_cache[chunk_text] = json.loads(metadata_result.strip())
            except Exception:
                self._meta_cache[chunk_text] = {}
        except Exception:
            self._meta_cache[chunk_text] = {}
        return self._meta_cache[chunk_text]
    
    def semantic_chunking(self, text: str) -> List[Piece]:
        prompt = f"""
        Analyze this document and identify natural semantic boundaries where topics change:
        
        Document: "{text}"
        
        Return JSON array of chunk boundaries as character indices:
        [0, 150, 300, 450, ...]
        Include rationale for each boundary.
        """
        try:
            boundaries_result = self._call_ai_json(prompt, max_tokens=1000)
            try:
                raw = json.loads(boundaries_result.strip())
            except Exception:
                raw = [0, len(text)]
        except Exception:
            raw = [0, len(text)]
        nums: List[int] = []
        for item in raw:
            if isinstance(item, (int, float)):
                nums.append(int(item))
            elif isinstance(item, str):
                try:
                    nums.append(int(item))
                except Exception:
                    pass
            elif isinstance(item, dict):
                for key in ("index", "position", "offset", "end"):
                    if key in item:
                        try:
                            nums.append(int(item[key]))
                        except Exception:
                            pass
                        break
        nums = sorted(set([n for n in nums if 0 <= n <= len(text)]))
        if not nums or nums[0] != 0:
            nums = [0] + nums
        if nums[-1] != len(text):
            nums.append(len(text))
        texts = []
        for i in range(len(nums) - 1):
            start = int(nums[i])
            end = int(nums[i + 1])
            t = text[start:end].strip()
            if t:
                texts.append(t)
        def build_piece(t: str) -> Piece:
            ct, conf = self.analyze_content_type(t)
            rel = self.extract_relationships(t)
            md = self._extract_metadata_for_chunk(t)
            return Piece(text=t, content_type=ct, confidence=conf, metadata=md, relationships=rel)
        chunks = []
        if texts:
            max_workers = min(4, len(texts))
            with ThreadPoolExecutor(max_workers=max_workers) as ex:
                for p in ex.map(build_piece, texts):
                    chunks.append(p)
        return chunks
    
    def parse_document(self, text: str) -> Parsed:
        structure_prompt = f"""
        Analyze the overall structure of this document:
        
        Document: "{text[:2000]}"
        
        Return JSON with:
        {{
            "document_type": "agent_specification|workflow_description|system_design",
            "sections": ["introduction", "requirements", "tools", "agents", ...],
            "complexity_level": "simple|medium|complex",
            "primary_domain": "software|business|scientific|general",
            "estimated_agents": number
        }}
        """
        try:
            structure_result = self._call_ai_json(structure_prompt, max_tokens=1000)
            try:
                structure = json.loads(structure_result.strip())
            except Exception:
                structure = {"sections": {"sections": []}}
        except Exception:
            structure = {"sections": {"sections": []}}
        chunks = self.semantic_chunking(text)
        metadata_prompt = f"""
        Extract high-level metadata from this agent system document:
        
        Document (first 1000 chars): "{text[:1000]}"
        
        Return JSON with: system_name, version, author, created_date, purpose, target_framework
        """
        try:
            metadata_result = self._call_ai_json(metadata_prompt, max_tokens=500)
            try:
                metadata = json.loads(metadata_result.strip())
            except Exception:
                metadata = {}
        except Exception:
            metadata = {}
        wf_prompt = f"""
        Classify the workflow type for this document. Choose one of:
        data_processing, content_generation, customer_support, automation, analytics
        Document: "{text[:1000]}"
        Return JSON like: {{"workflow_type": "customer_support"}}
        """
        wf_result = self._call_ai_json(wf_prompt, max_tokens=60)
        wf_obj = {}
        try:
            wf_obj = json.loads(wf_result.strip())
        except Exception:
            wf_obj = {}
        wt = wf_obj.get('workflow_type')
        if not wt:
            wf_prompt2 = "Return only JSON with key workflow_type and one of: data_processing, content_generation, customer_support, automation, analytics. Text: \"" + text[:600] + "\""
            wf_result2 = self._call_ai_json(wf_prompt2, max_tokens=40)
            try:
                wf_obj2 = json.loads(wf_result2.strip())
                wt = wf_obj2.get('workflow_type')
            except Exception:
                wt = None
        metadata['detected_workflow_type'] = wt or 'automation'
        return Parsed(
            chunks=chunks,
            metadata=metadata,
            structure=structure
        )
    
    def parse_file(self, file_path: str) -> Parsed:
        with open(file_path, 'r', encoding='utf-8') as f:
            text = f.read()
        return self.parse_document(text)