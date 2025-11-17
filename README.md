# Multi-Agent Workflow Generator

A Python-based system that converts natural language requirements into structured workflows using multiple AI agents.

## Features
- Multi-agent pipeline for workflow generation
- Parallel execution and branching capabilities
- KPI tracking and measurable goals
- Schema validation and error handling
- Support for various workflow types (customer support, content creation, data analytics)

## Setup

1. **Install dependencies:**
   ```bash
   pip install -r requirements.txt
   ```

2. **Set up environment:**
   ```bash
   # Add your OpenAI API key to .env file
   echo "OPENAI_API_KEY=your-api-key" > .env
   ```

## Usage

**Generate a workflow from a text document:**
```bash
python meta_agent_system.py test_documents/customer_support.txt
```

**Available test documents:**
- `test_documents/customer_support.txt`
- `test_documents/content_creation.txt` 
- `test_documents/data_analytics.txt`

**Output:**
- `generated_workflow.json` - Generated workflow structure
- Console output with validation results

## Architecture

The system uses specialized agents:
- **Intent Detector**: Identifies workflow purpose
- **Structure Extractor**: Extracts key components
- **Context Analyzer**: Analyzes requirements context
- **Domain Specialist**: Provides domain expertise
- **Relationship Mapper**: Maps component relationships
- **Gap Analyzer**: Identifies missing elements
- **Validation Agent**: Validates workflow structure

## Requirements

- Python 3.8+
- OpenAI API key
- Dependencies listed in requirements.txt