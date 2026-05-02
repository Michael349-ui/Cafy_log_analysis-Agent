# IXIA Log Analysis Agent - Codex MCP

An intelligent root cause analysis (RCA) agent for IXIA network test logs using **Model Context Protocol (MCP)** and **Retrieval-Augmented Generation**. This agent analyzes IXIA traffic and protocol failure logs to identify issues and provide actionable RCA through compact knowledge retrieval and memory learning.

## 🚀 Features

- **Intelligent Log Parsing**: Extracts primary failing APIs, error signatures, and workflow sequences from IXIA logs
- **Retrieval Toolkit (RTK)**: Compact fact extraction from knowledge base without large context chunks
- **Knowledge Base Integration**: Retrieves relevant IXIA API documentation and failure patterns
- **Memory Learning**: Stores analysis history and learns from corrected feedback for improved recommendations
- **MCP Server Mode**: Runs as a Model Context Protocol server for integration with AI tools like Codex
- **Cloud-Ready Architecture**: Optional proprietary cloud hosting for centralized knowledge base and memory
- **Multi-Domain Analysis**: Handles traffic failures, protocol failures, and generic IXIA errors
- **Workflow Validation**: Detects missing API call sequences (e.g., start_protocols before traffic operations)

## 🛠️ Technologies Used

- **Python** - Core language
- **Pydantic** - Data validation and schemas
- **FastAPI** - Cloud API server framework
- **Uvicorn** - ASGI server for FastAPI
- **Model Context Protocol (MCP)** - Tool integration protocol
- **Retrieval-Augmented Analysis** - Knowledge retrieval without LLM dependencies
- **JSON** - Knowledge base storage
- **AST Parsing** - Dynamic API signature extraction from ixia.py
- **Memory Store** - Learning from feedback corrections

## 📋 Prerequisites

- Python 3.8+
- IXIA network testing knowledge (optional for operation)

## ⚡ Quick Start

### Local Usage

1. **Setup environment**:
```bash
# Clone repository
git clone <your-repo-url>
cd _langchain_mcp

# Create virtual environment
python -m venv myenv
myenv\Scripts\activate  # Windows
# source myenv/bin/activate  # Linux/Mac

# Install dependencies
pip install -r requirements.txt
```

2. **Run analysis**:
```bash
# Analyze a log file
python codex_mcp.py --log-file path\to\ixia_failure.log

# Or pipe log content
type ixia_failure.log | python codex_mcp.py

# Interactive mode (paste log)
python codex_mcp.py
```

### MCP Server for AI Tools

Add to your MCP configuration (e.g., for Codex):

```json
{
  "mcpServers": {
    "ixia-log-analyzer": {
      "command": "python",
      "args": ["path\\to\\codex_mcp.py", "--mcp-server"],
      "env": {
        "MCP_SERVER_URL": "http://localhost:8080"
      },
      "description": "IXIA Log Analysis RCA Agent - Root Cause Analysis for Network Test Failures"
    }
  }
}
```

## ⚙️ Configuration

Create `.env` file (copy from `.env.example` if available):

```env
# Cloud Knowledge Base (optional - leave empty for local mode)
CLOUD_KB_URL=https://your-api.com
CLOUD_KB_API_KEY=your-key

# MCP Server
MCP_SERVER_URL=http://localhost:8080

# Optional: API key for cloud memory
CODEX_API_KEY=your-codex-key
```

## 🏗️ Project Architecture

```
_langchain_mcp/
├── codex_mcp.py                    # Main entry point / MCP server
├── cloud_knowledge_server.py      # FastAPI cloud API server
├── mcp_server_config.json         # MCP configuration template
├── requirements.txt                # Python dependencies
├── .env                            # Environment configuration
│
├── log_analysis_agent/
│   ├── __init__.py
│   ├── agent.py                    # Main LogAnalysisAgent class
│   ├── parser.py                   # Log parsing and summarization
│   ├── knowledge.py                # Local knowledge base manager
│   ├── memory.py                   # Local memory store
│   ├── cloud_knowledge.py          # Cloud knowledge client
│   ├── cloud_memory.py             # Cloud memory client
│   ├── providers.py                # MCP client implementation
│   ├── retrieval_tools.py          # Retrieval Toolkit (RTK) for facts
│   ├── feedback.py                 # Feedback recording system
│   ├── schemas.py                  # Pydantic data models
│   └── bootstrap.py                # Package bootstrapping
│
├── knowledge_base/
│   ├── correct_workflow.json       # Valid IXIA API call sequences
│   ├── protocol_failures.json      # Protocol configuration failures
│   ├── traffic_failures.json       # Traffic API failures
│   └── ixia.py                     # IXIA Python API reference
│
├── prompts/
│   └── system_prompt.py            # System prompt for MCP analysis
│
└── myenv/                         # Virtual environment (ignored)
```

## 🔧 Core Logic and Algorithms

### Retrieval Toolkit (RTK)
The **Retrieval Toolkit** provides compact, structured facts for RCA without requiring large context windows:

- **API Signature Extraction**: Parses `ixia.py` AST to extract function signatures, required/optional parameters
- **Workflow Validation**: Checks for missing prerequisite API calls (e.g., `start_protocols()` before traffic operations)
- **Error Signature Matching**: Identifies common error patterns and maps to known failure cases
- **Memory Corrections**: Retrieves past corrected analyses for similar issues
- **Log Signal Detection**: Extracts boolean flags from log text (traffic not started, missing stats views, etc.)

### Analysis Pipeline
1. **Log Parsing**: Extract primary failing API, error messages, workflow sequence
2. **Fact Retrieval**: Use RTK to gather compact facts from knowledge base
3. **Memory Search**: Find similar past issues and corrections
4. **MCP Tool Calls**: Invoke analysis tools via Model Context Protocol
5. **Verdict Generation**: Determine issue type (workflow, parameter, code issue)
6. **Memory Learning**: Store analysis for future improvement

### MCP Integration
- **Tool Definitions**: `analyze_ixia_log` and `record_feedback` tools
- **JSON-RPC Protocol**: Handles tool calls from AI assistants
- **Context Provision**: Supplies structured facts instead of raw logs
- **Feedback Loop**: Records corrections to improve future analyses

## 🛠️ Available MCP Tools

| Tool | Description | Parameters |
|------|-------------|------------|
| `analyze_ixia_log` | Analyze IXIA logs and provide RCA | `log_text` (string), `include_context` (boolean) |
| `record_feedback` | Record corrected RCA feedback for learning | `verdict`, `primary_failure_api`, `root_cause`, `evidence`, `resolution` |

## ☁️ Cloud Deployment (Proprietary)

### Host Your Own Knowledge Base

1. **Deploy the cloud server**:
```bash
# Install cloud dependencies
pip install fastapi uvicorn

# Run server
uvicorn cloud_knowledge_server:app --host 0.0.0.0 --port 8080
```

2. **Set environment variables**:
```env
CLOUD_KB_URL=https://your-hosted-api.com
CLOUD_KB_API_KEY=your-proprietary-key
```

3. **Client configuration**: Set `CLOUD_KB_URL` and `CLOUD_KB_API_KEY` in client `.env` files

### Cloud Benefits

- **Proprietary Knowledge Protection**: IXIA domain knowledge stays secure
- **API Authentication**: Clients need valid API keys
- **Centralized Learning**: All feedback stored in your cloud
- **Scalable Architecture**: Add knowledge without distributing files
- **Multi-Tenant Support**: Different clients can have different knowledge scopes

## 🧪 Development

### Run Tests
```bash
python -m pytest
```

### Add Knowledge Base Entries

Edit JSON files in `knowledge_base/`:
- `traffic_failures.json` - Traffic API failures (apply, start, get_stats)
- `protocol_failures.json` - Protocol configuration failures
- `generic_failures.json` - General IXIA errors
- `correct_workflow.json` - Valid API call sequences

### Extend RTK Facts

Modify `retrieval_tools.py` to add new fact types:
- API documentation summaries
- Parameter validation rules
- Workflow dependencies
- Error pattern matching

## 📊 Analysis Capabilities

### Supported Failure Domains
- **Traffic Failures**: apply_traffic, start_traffic, get_stats, regenerate_traffic
- **Protocol Failures**: start_protocols, protocol configuration issues
- **Generic Failures**: Session connection, object resolution, parameter validation

### Verdict Types
- `workflow_issue`: Missing prerequisite API calls
- `parameter_issue`: Invalid or missing parameters
- `code_issue`: API usage errors
- `inconclusive`: Requires manual review

### Memory Learning
- Stores analysis fingerprints
- Learns from user corrections
- Improves recommendations over time
- Supports both local and cloud storage

## 🔑 Keywords

**IXIA**, **Log Analysis**, **Root Cause Analysis**, **Network Testing**, **Traffic Analysis**, **Protocol Failures**, **Model Context Protocol**, **MCP Server**, **Retrieval Toolkit**, **Knowledge Base**, **Memory Learning**, **Retrieval-Augmented Generation**, **FastAPI**, **Pydantic**, **Python**, **AI Tools Integration**, **Codex MCP**, **Network Automation**, **Test Automation**, **Failure Diagnostics**

## 📄 License

Proprietary - Contact your organization for licensing information.