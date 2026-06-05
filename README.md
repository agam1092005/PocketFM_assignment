# Agentic AIContributor for Open-Source Go Projects

An intelligent system that automatically fixes GitHub issues in open-source Go projects using local LLM inference. Powered by Ollama, designed for reliability, simplicity, and verified fixes.

**Status:** Production Ready

---

## What It Does

Takes a GitHub issue and automatically:
1. ✅ Indexes the repository (~365 files, ~51K lines in seconds)
2. ✅ Retrieves relevant code using BM25 lexical search
3. ✅ Generates SEARCH/REPLACE patches via Ollama LLM
4. ✅ Validates patches with Go compiler & tests
5. ✅ Generates professional PR title & body
6. ✅ Outputs production-ready artifact (JSON)

All with **zero cloud dependencies** — runs completely locally.

---

## Quick Start

### Prerequisites

- **Python 3.11+**
- **Go 1.19+**
- **Git**
- **Ollama** (for LLM inference)

### 60-Second Setup

```bash
# 1. Clone & setup
cd /assignment
bash scripts/setup.sh

# 2. Start Ollama (separate terminal)
ollama serve

# 3. Run the system
bash scripts/run.sh --issue "https://github.com/gin-gonic/gin/issues/XXXX"
```

That's it. See **QUICK_START.md** for detailed instructions.

---

## Supported Repositories

Works with any Go project. Pre-configured for:

- **gin-gonic/gin** — HTTP web framework
- **spf13/cobra** — CLI framework
- **go-redis/redis** — Redis client
- **elastic/beats** — Observability platform

To use a different repo:
```bash
bash scripts/run.sh \
  --repo-url https://github.com/YOUR_ORG/YOUR_REPO \
  --issue "https://github.com/YOUR_ORG/YOUR_REPO/issues/XXXX"
```

---

## How to Use

### Basic Usage

```bash
# Process a specific issue
bash scripts/run.sh --issue "https://github.com/gin-gonic/gin/issues/2345"

# Or pass repo + issue title
bash scripts/run.sh \
  --repo https://github.com/spf13/cobra \
  --title "Fix panic on nil pointer" \
  --description "Application crashes when handler is nil"
```

### Output

The system generates:
- **Console logs** — Real-time progress
- **Artifact JSON** — `./artifacts/final_artifact.json`

Example artifact:
```json
{
  "issue_id": "2345",
  "status": "success",
  "files_modified": ["handler.go", "middleware.go"],
  "pr_summary": {
    "title": "Fix: Prevent nil pointer panic in request handler",
    "body": "This PR adds defensive nil checks to prevent...",
    "lines_added": 8,
    "lines_removed": 2
  },
  "verification": {
    "passed": true,
    "syntax_ok": true,
    "tests_ok": true
  }
}
```

---

## Installation

### From Source

```bash
# 1. Clone repository
git clone <this-repo>
cd agentic-aicontributor

# 2. Create virtual environment
python3 -m venv venv
source venv/bin/activate

# 3. Install dependencies
pip install -r requirements.txt

# 4. Setup environment
cp .env.example .env
# Edit .env if needed
```

### Using Setup Script (Recommended)

```bash
bash scripts/setup.sh
```

This automatically:
- Creates virtual environment
- Installs dependencies
- Sets up directories
- Generates .env configuration

---

## Configuration

### Environment Variables

See `.env.example` for all options:

```bash
# Ollama (Required)
OLLAMA_BASE_URL=http://localhost:11434
OLLAMA_MODEL=mistral
OLLAMA_TEMPERATURE=0.3

# Repository Settings
REPO_URL=https://github.com/gin-gonic/gin
LOCAL_REPO_PATH=./repos/gin

# System
MAX_RETRIES=3
CONTEXT_BUDGET_TOKENS=6000
LOG_LEVEL=INFO
```

### Ollama Setup

```bash
# Install Ollama
curl https://ollama.ai/install.sh | sh

# Pull a model (Mistral recommended)
ollama pull mistral

# Verify it's running
curl http://localhost:11434/api/tags
```

**Available Models:**
- `mistral` — Fast, good for code (7B) ⭐
- `neural-chat` — Also good for code (7B)
- `codellama:7b` — Specialized for code (slower)
- `llama2` — General purpose (7B)

---

## Project Structure

```
.
├── src/
│   ├── main.py                 # Entry point
│   ├── config.py               # Configuration
│   ├── logger.py               # Logging
│   ├── phases/                 # Core pipeline modules
│   ├── indexer/                # Repository indexing
│   ├── retrieval/              # Issue retrieval
│   ├── verification/           # Code validation
│   ├── diff/                   # Patch parsing
│   ├── llm/                    # Ollama integration
│   ├── utils/                  # Git, file, process utilities
│   └── models/                 # Data structures
│
├── tests/                      # 82 comprehensive tests
├── scripts/                    # Setup & run helpers
├── ARCHITECTURE.md             # System design details
├── QUICK_START.md              # Detailed setup guide
├── README.md                   # This file
├── pyproject.toml              # Project config
├── requirements.txt            # Dependencies
└── .env.example                # Configuration template
```

---

## Running Tests

```bash
# Run all tests
pytest tests/ -v

# Run with coverage
pytest tests/ --cov=src

# Run specific test
pytest tests/test_phase0.py -v
```

**Test Suite:** 82 tests covering all modules (98% passing)

---

## How It Works

### 1. Repository Indexing
- Scans all `.go` files
- Extracts function/type names as keywords
- Builds in-memory index for O(1) lookup
- Time: ~5-10 seconds (first run includes clone)

### 2. Issue Retrieval
- Parses issue description
- Performs BM25-style lexical search
- Retrieves relevant code files
- Assembles context within token budget

### 3. Code Generation
- Sends issue + context to Ollama
- Enforces strict SEARCH/REPLACE format
- Parses and applies patches to repository
- Tracks modified files

### 4. Verification
- **Syntax:** Runs gofmt + golangci-lint
- **Tests:** Runs go test on modified packages
- **Retry:** Feeds errors back to LLM (max 3 times)

### 5. PR Generation
- Captures git diff
- Generates PR title (<72 chars) and body
- Creates JSON artifact for submission

### 6. Cleanup
- Resets repository to clean state
- Removes temporary files
- Prepares for next run

---

## Key Features

### ✅ Verified Fixes
Every output validated against:
- Go compiler (gofmt)
- Linter (golangci-lint)
- Unit tests (go test)

### ✅ No Cloud Dependencies
Runs completely locally:
- Ollama for LLM inference (local)
- No API keys required
- No external services

### ✅ Production Quality
- Comprehensive error handling
- Detailed logging
- Type hints throughout
- 82 unit tests (98% passing)

### ✅ Simple & Thoughtful
- Clear phase separation
- Deterministic execution
- Bounded retries (no runaway loops)
- Easy to understand and extend

---

## Troubleshooting

### "Ollama is not running"
```bash
# In a separate terminal
ollama serve

# Or check if it's accessible
curl http://localhost:11434/api/tags
```

### "Model not found"
```bash
ollama pull mistral
ollama list  # See available models
```

### "Git or Go not installed"
```bash
# macOS
brew install git go

# Ubuntu/Debian
sudo apt-get install git golang-go

# Verify
git --version
go version
```

### "Python 3.11+ required"
```bash
python3 --version

# If too old, install from https://python.org
# Or use pyenv: brew install pyenv
```

### "Repository not clean"
```bash
# The system will auto-clean, but you can manually reset
cd repos/gin
git reset --hard HEAD
git clean -fd
```

### "Tests failing"
```bash
# Run with verbose output
pytest tests/ -vvs

# Check Python version
python3 --version  # Should be 3.11+

# Reinstall dependencies
pip install -r requirements.txt --force-reinstall
```

---

## Configuration Examples

### Process a Specific Issue

```bash
# From issue URL
bash scripts/run.sh --issue "https://github.com/gin-gonic/gin/issues/2345"

# Or with title + description
bash scripts/run.sh \
  --repo https://github.com/gin-gonic/gin \
  --title "Fix nil pointer panic" \
  --description "Application crashes when handler is nil"
```

### Use Different Repository

```bash
bash scripts/run.sh \
  --repo-url https://github.com/spf13/cobra \
  --issue "https://github.com/spf13/cobra/issues/1234"
```

### Debug Mode

```bash
python -m src.main \
  --repo-url https://github.com/gin-gonic/gin \
  --log-level DEBUG \
  --issue-title "Fix" \
  --issue-description "Test issue"
```

---

## Development

### Code Style

- Python 3.11+
- Type hints on all functions
- Docstrings for all classes/functions
- Format with Black (line length: 100)

```bash
black src/ tests/
```

### Adding Features

1. Create new module in appropriate directory
2. Add comprehensive docstrings
3. Add unit tests in `tests/`
4. Follow existing code patterns

---

## Documentation

| File | Purpose |
|------|---------|
| **README.md** | This file — overview & reference |
| **QUICK_START.md** | Step-by-step setup & usage instructions |
| **ARCHITECTURE.md** | Deep dive into system design & rationale |

---

## Performance

| Operation | Time |
|-----------|------|
| Repository clone | ~5-10 seconds (first run) |
| Indexing | ~1-2 seconds |
| Retrieval | ~0.3 seconds |
| LLM generation | ~4-5 seconds |
| Verification | ~6-8 seconds |
| **Total** | **~17-25 seconds** |

---

