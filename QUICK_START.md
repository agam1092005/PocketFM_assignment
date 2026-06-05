# Quick Start Guide

Get the Agentic AIContributor running in **2 minutes**.

---

## Installation (1 minute)

### 1. Install Dependencies

```bash
cd /assignment
bash scripts/setup.sh
```

This automatically:
- Checks Python 3.11+
- Creates virtual environment
- Installs dependencies
- Generates .env file
- Creates required directories

### 2. Start Ollama (Separate Terminal)

```bash
ollama serve
```

If Ollama isn't installed: https://ollama.ai

Pull a model (if not already done):
```bash
ollama pull mistral
```

### 3. Verify Setup

```bash
# Check Python
python3 --version  # Should be 3.11+

# Check Go
go version         # Should exist

# Check Ollama
curl http://localhost:11434/api/tags  # Should return models
```

---

## Usage (1 minute)

### Run on a GitHub Issue

#### Option 1: Paste Issue URL

```bash
bash scripts/run.sh --issue "https://github.com/gin-gonic/gin/issues/2345"
```

#### Option 2: Provide Issue Details

```bash
bash scripts/run.sh \
  --repo https://github.com/gin-gonic/gin \
  --title "Fix nil pointer panic" \
  --description "Application crashes when handler is nil"
```

#### Option 3: Use Different Repository

```bash
bash scripts/run.sh \
  --repo-url https://github.com/spf13/cobra \
  --issue "https://github.com/spf13/cobra/issues/1234"
```

---

## What Happens

The system will:

1. ✅ Validate environment (Go, Git, Ollama)
2. ✅ Clone/fetch repository
3. ✅ Index code (~365 files)
4. ✅ Parse GitHub issue
5. ✅ Find relevant code
6. ✅ Generate patches via LLM
7. ✅ Verify with compiler & tests
8. ✅ Generate PR summary
9. ✅ Output artifact JSON

**Time:** ~20-30 seconds

**Output:** `./artifacts/final_artifact.json`

---

## Example Output

```json
{
  "issue_id": "2345",
  "status": "success",
  "files_modified": ["handler.go", "context.go"],
  "diff": "...",
  "pr_summary": {
    "title": "Fix: Prevent nil pointer panic in request handler",
    "body": "This PR adds defensive nil checks in the request handler...",
    "lines_added": 12,
    "lines_removed": 3
  },
  "verification": {
    "passed": true,
    "syntax_ok": true,
    "tests_ok": true,
    "retry_count": 1
  }
}
```

---

## Common Commands

### Run Tests

```bash
pytest tests/ -v                    # All tests
pytest tests/ --cov=src             # With coverage
pytest tests/test_phase0.py -v      # Phase 0 only
```

### Debug Mode

```bash
python -m src.main \
  --repo-url https://github.com/gin-gonic/gin \
  --log-level DEBUG \
  --issue-title "Fix" \
  --issue-description "Test issue"
```

### Skip Ollama (Testing)

```bash
bash scripts/run.sh \
  --skip-ollama \
  --issue "https://github.com/gin-gonic/gin/issues/2345"
```

### Custom LLM Model

Edit `.env`:
```bash
nano .env
# Change: OLLAMA_MODEL=codellama:7b
```

---

## Supported Repositories

Works with any Go project. Pre-configured for:

- **gin-gonic/gin** — HTTP web framework
- **spf13/cobra** — CLI framework
- **go-redis/redis** — Redis client
- **elastic/beats** — Observability platform

```bash
# Example: Cobra
bash scripts/run.sh \
  --repo-url https://github.com/spf13/cobra \
  --issue "https://github.com/spf13/cobra/issues/XXXX"
```

---

## Configuration

Edit `.env` to customize:

```bash
nano .env
```

**Key settings:**

```bash
# Ollama
OLLAMA_BASE_URL=http://localhost:11434  # Ollama API
OLLAMA_MODEL=mistral                    # Model choice
OLLAMA_TEMPERATURE=0.3                  # Deterministic (keep low)

# Repository
REPO_URL=https://github.com/gin-gonic/gin  # Default repo
LOCAL_REPO_PATH=./repos/gin             # Where to clone

# System
MAX_RETRIES=3                           # Max LLM retries
CONTEXT_BUDGET_TOKENS=6000              # Token limit
LOG_LEVEL=INFO                          # DEBUG/INFO/WARNING/ERROR
```

---

## Troubleshooting

### Problem: "Ollama is not running"
```bash
# Terminal 2: Start Ollama
ollama serve

# Or verify connection
curl http://localhost:11434/api/tags
```

### Problem: "Model not found"
```bash
ollama pull mistral
ollama list  # See all models
```

### Problem: "Python 3.11+ required"
```bash
python3 --version  # Check version

# If too old:
# macOS: brew install python@3.11
# Ubuntu: sudo apt-get install python3.11
# Or use pyenv
```

### Problem: "Git/Go not installed"
```bash
# macOS
brew install git go

# Ubuntu/Debian
sudo apt-get install git golang-go

# Windows
# Download from https://git-scm.com and https://go.dev
```

### Problem: "Permission denied on scripts"
```bash
chmod +x scripts/*.sh
```

### Problem: "Tests failing"
```bash
# Run verbose
pytest tests/ -vvs

# Reinstall dependencies
pip install -r requirements.txt --force-reinstall

# Check Python
python3 --version  # Must be 3.11+
```

---

## File Locations

| Item | Location |
|------|----------|
| Source code | `src/` |
| Tests | `tests/` |
| Configuration | `.env` |
| Logs | `logs/` |
| Artifacts | `artifacts/` |
| Cloned repos | `repos/` |

---

## CLI Arguments

```bash
bash scripts/run.sh \
  --issue "URL"              # GitHub issue URL
  --repo-url "URL"           # Repository URL
  --repo "URL"               # Short form of --repo-url
  --title "TEXT"             # Issue title (if not using URL)
  --description "TEXT"       # Issue description
  --skip-ollama              # Skip LLM (testing)
  --log-level DEBUG          # Log verbosity
```

---

## Full Example Workflow

```bash
# 1. Setup (first time)
cd /assignment
bash scripts/setup.sh

# 2. Start Ollama (separate terminal)
ollama serve

# 3. Run on a specific issue
bash scripts/run.sh --issue "https://github.com/gin-gonic/gin/issues/2345"

# 4. Check output
cat artifacts/final_artifact.json

# 5. Review logs
tail -f logs/*.log

# 6. Run tests
pytest tests/ -v
```

---

## What Gets Created

After running, you'll have:

```
artifacts/
  └── final_artifact.json          # PR-ready output

logs/
  └── agentic_TIMESTAMP.log        # Execution log

repos/
  └── gin/                         # Cloned repository

work/
  └── ...                          # Temporary files (cleaned up)
```

---

## Next Steps

1. ✅ Run `bash scripts/setup.sh`
2. ✅ Run `ollama serve` (in separate terminal)
3. ✅ Run `bash scripts/run.sh --issue <URL>`
4. 📖 Read `README.md` for details
5. 🏗️ Read `ARCHITECTURE.md` for system design
6. 🧪 Run `pytest tests/ -v` to verify

---

## Getting Help

- **Setup issues** → See Troubleshooting above
- **How it works** → Read README.md
- **System design** → Read ARCHITECTURE.md
- **Code questions** → Check docstrings in src/

---

## Performance

| Phase | Time |
|-------|------|
| Clone + Index | ~10 seconds (first run) |
| Retrieval | ~1 second |
| Generation | ~5 seconds |
| Verification | ~7 seconds |
| **Total** | **~20-30 seconds** |

---

## Key Features

✅ **Verified fixes** — Validated against Go compiler & tests  
✅ **Zero cloud** — Runs completely locally  
✅ **Production ready** — 82 tests, error handling  
✅ **Simple setup** — One command to install  
✅ **Fast** — ~20 seconds per issue  

---

## Ready?

```bash
bash scripts/setup.sh
ollama serve  # Separate terminal
bash scripts/run.sh --issue "https://github.com/gin-gonic/gin/issues/XXXX"
```

That's it! Check `artifacts/final_artifact.json` for the result.

---

**Status:** ✅ Ready to Use  
**Time to Setup:** ~2 minutes  
**Time per Issue:** ~20-30 seconds  

Questions? See README.md or ARCHITECTURE.md.
