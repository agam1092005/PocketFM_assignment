# Agentic AIContributor for Open-Source Go Projects

## Architecture Document

**Version:** 1.0
**Target Repository:** gin-gonic/gin  
**LLM Backend:** Ollama (Local, Open-Source Models)  
**Status:** Completed

---

## Table of Contents

1. [System Overview](#system-overview)
2. [Refined Architecture](#refined-architecture)
3. [Phase Breakdown](#phase-breakdown)
4. [Design Choices](#design-choices)
5. [Ollama Integration](#ollama-integration)
6. [Error Handling & State Management](#error-handling--state-management)
7. [Data Flow](#data-flow)
8. [Correctness Properties](#correctness-properties)
9. [Testing Strategy](#testing-strategy)
10. [Implementation Roadmap](#implementation-roadmap)

---

## System Overview

The Agentic AIContributor is a deterministic, bounded LLM agent that transforms GitHub issues into production-quality code changes for open-source Go projects. The system is designed to be **simple, thoughtful, and reliable**—prioritizing surgical, verified fixes over autonomous exploration.

### Core Principle
**Minimize LLM autonomy, maximize verification fidelity.**

The system treats the LLM as a **code generation tool**, not an independent agent. Every output is validated against the Go compiler, tests, and linters before being accepted. If validation fails, feedback is fed back to the LLM in a **bounded ReAct loop** (max 3 retries).

---

## Refined Architecture

### High-Level Pipeline

```
┌─────────────────────────────────────────────────────────────┐
│ PHASE 0: Pre-Flight Checks                                  │
│ - Clone/fetch repo                                          │
│ - Checkout issue commit                                     │
│ - Validate build environment                                │
└──────────────┬──────────────────────────────────────────────┘
               │
┌──────────────▼──────────────────────────────────────────────┐
│ PHASE 1: Repository Ingestion & Indexing (MVP)              │
│ - Parse issue description                                   │
│ - Keyword extraction (function names, file paths, errors)   │
│ - Text-based chunking (file-level, NOT AST yet)            │
│ - Store in memory index                                     │
└──────────────┬──────────────────────────────────────────────┘
               │
┌──────────────▼──────────────────────────────────────────────┐
│ PHASE 2: Issue Parsing & Retrieval (Hybrid MVP)             │
│ - Lexical search (BM25-style keyword matching)              │
│ - Retrieve relevant files and related _test.go              │
│ - Assemble context with issue + code chunks                 │
│ - Prune to context window budget (6K tokens)                │
└──────────────┬──────────────────────────────────────────────┘
               │
┌──────────────▼──────────────────────────────────────────────┐
│ PHASE 3: Code Modification (LLM Coder)                      │
│ - Invoke Ollama model with strict prompt                    │
│ - Force SEARCH/REPLACE block format output                  │
│ - Parse and validate diff structure                         │
│ - Apply patch to local files                                │
└──────────────┬──────────────────────────────────────────────┘
               │
┌──────────────▼──────────────────────────────────────────────┐
│ PHASE 4: Incremental Verification (Syntax-Fast, Logic-Loop) │
│                                                              │
│ 4a. Syntax Check (Fast-Fail):                               │
│     - Run: gofmt -w                                         │
│     - Run: golangci-lint                                    │
│     - If fails → Feed error to LLM, retry (MAX_RETRIES=3)  │
│                                                              │
│ 4b. Logic Check (Test Loop):                                │
│     - Run: go test [modified_packages_only]                │
│     - If fails → Feed error to LLM, retry (MAX_RETRIES=3)  │
│     - If passes → Proceed to finalization                   │
└──────────────┬──────────────────────────────────────────────┘
               │
┌──────────────▼──────────────────────────────────────────────┐
│ PHASE 5: Finalization & PR Generation                       │
│ - Capture git diff                                          │
│ - Invoke Ollama for PR summary generation                   │
│ - Generate PR Title & Body                                  │
│ - Output final artifact (diff + PR summary)                 │
└──────────────┬──────────────────────────────────────────────┘
               │
┌──────────────▼──────────────────────────────────────────────┐
│ PHASE 6: Cleanup & State Reset                              │
│ - Execute git reset --hard                                  │
│ - Execute git clean -fd                                     │
│ - Remove temporary files/logs                               │
│ - Ensure next run starts clean                              │
└─────────────────────────────────────────────────────────────┘
```

---

## Phase Breakdown

### Phase 0: Pre-Flight Checks

**Purpose:** Ensure the repository is in a known, clean state before processing.

**Inputs:**
- Repository URL (e.g., `https://github.com/gin-gonic/gin`)
- Issue ID or commit hash for the fix

**Operations:**
1. Clone the repository (or fetch latest if already cloned)
2. Identify the commit that fixed the issue
3. Checkout the parent commit (the state before the fix)
4. Verify Go toolchain is installed and functional
5. Run `go mod download` to ensure dependencies are available

**Outputs:**
- Clean git tree at pre-fix state
- All dependencies cached locally

**Error Handling:**
- If repo clone fails → Exit with descriptive error
- If Go toolchain missing → Provide installation instructions
- If commit not found → Exit and ask for clarification

---

### Phase 1: Repository Ingestion & Indexing (MVP)

**Purpose:** Build a lightweight, in-memory index of the repository for fast retrieval.

**Design Choice: Text-Based Over AST (MVP)**
- **Why defer AST parsing:** Parsing Go's AST with build tags, vendored deps, and cgo is complex. Start with text-based chunking to prove the LLM can write valid patches when given good context.
- **When to upgrade:** After Phase 3 (Code Modification) consistently produces syntactically valid Go, invest in AST-aware chunking for better precision.

**Mechanism:**
1. **File Discovery:** Recursively scan the repository for `.go` files, excluding vendor and build directories.
2. **Text Chunking:** Split files at logical boundaries:
   - Each file is a chunk
   - For very large files (>2K lines), split by package-level blocks (functions, methods, types)
3. **Index Structure:**
   ```python
   {
       "file_path": str,           # e.g., "gin.go"
       "package": str,             # e.g., "github.com/gin-gonic/gin"
       "content": str,             # Full file or block text
       "keywords": List[str],      # Extracted: function names, type names
       "is_test": bool,            # True if *_test.go
   }
   ```
4. **In-Memory Storage:** Load into a simple dictionary keyed by file path for O(1) retrieval.

**Outputs:**
- In-memory index (Dict[str, FileChunk])
- Keyword index (Dict[str, List[FileChunk]]) for fast lexical lookup

**Scalability Note:**
- MVP assumes repository fits in memory (gin ~400 files, ~50K LOC total: fine)
- For larger projects, upgrade to ChromaDB or Qdrant later

---

### Phase 2: Issue Parsing & Retrieval (Hybrid MVP)

**Purpose:** Map the GitHub issue to relevant code chunks using hybrid search.

**Design Choice: Lexical (BM25) + Semantic (Future)**
- **MVP:** Implement lexical search only (keyword matching, regex extraction)
- **Future:** Add semantic vectors once lexical baseline works

**Mechanism:**

#### 2a. Issue Parsing
1. Extract issue title, description, and any code snippets
2. Use regex to identify:
   - Mentioned function/method names (e.g., `func foo()` or `foo()`)
   - File paths or package names (e.g., `auth/middleware.go`)
   - Error messages or stack traces (e.g., `panic:`, `error:`)
   - Variable names (e.g., `ctx`, `router`)

#### 2b. Lexical Retrieval (BM25-style)
1. For each extracted keyword, search the index for matching files
2. Score files by:
   - Exact matches in file path or package name (highest priority)
   - Function/type name matches in content
   - Keyword frequency in file
3. Sort by score, return top-k results (k=5–10)

#### 2c. Test File Association
1. For each retrieved file `foo.go`, also retrieve `foo_test.go` if it exists
2. This ensures the verifier has test context when running

#### 2d. Context Assembly
1. Concatenate:
   - Full issue text
   - Retrieved code chunks (in ranked order)
2. Token count to ensure within budget (~6K tokens for MVP)
3. If exceeds budget, drop lowest-ranked chunks
4. Return assembled context

**Outputs:**
- Assembled prompt context (issue + code chunks)
- List of modified packages (for Phase 4 test isolation)

---

### Phase 3: Code Modification (LLM Coder with Ollama)

**Purpose:** Generate a valid, localized patch using the LLM.

**Design Choice: Strict SEARCH/REPLACE Format**
- Forces the LLM to output surgical, verifiable changes
- Prevents full-file rewrites that accidentally break unrelated code

**Mechanism:**

#### 3a. Prompt Structure
```
You are an expert Go developer. Your task is to fix a GitHub issue in the gin-gonic/gin repository.

ISSUE DESCRIPTION:
{issue_text}

RELEVANT CODE:
{code_chunks}

INSTRUCTIONS:
1. Analyze the issue and identify the root cause.
2. Generate a fix using ONLY the SEARCH/REPLACE format below.
3. Each SEARCH block must match EXACTLY one contiguous code block from the relevant code.
4. Each REPLACE block must be a valid Go code replacement.
5. Output one or more SEARCH/REPLACE blocks, separated by "---".

SEARCH/REPLACE FORMAT:
---
SEARCH:
{exact_code_block}

REPLACE:
{corrected_code_block}
---

CONSTRAINTS:
- Do NOT rewrite entire files.
- Do NOT change function signatures without justification.
- Do NOT add new dependencies.
- Ensure your fix is minimal and focused.

Now generate your fix:
```

#### 3b. LLM Invocation (Ollama)
1. Send prompt to Ollama model endpoint (default: `http://localhost:11434/api/generate`)
2. Configure:
   - Model: `mistral` (default), or user-specified
   - Temperature: 0.3 (low, deterministic)
   - Max tokens: 2000
3. Stream response to handle long outputs

#### 3c. Diff Parser
1. Parse LLM response to extract SEARCH/REPLACE blocks
2. Validate structure:
   - Each SEARCH block is non-empty
   - Each REPLACE block is non-empty
   - At least one valid block exists
3. If parsing fails, return error (will trigger retry in Phase 4)

#### 3d. Patch Application
1. For each SEARCH/REPLACE block:
   - Find exact match in the repository files
   - Replace with REPLACE block
   - Write updated file to disk
2. If a SEARCH block not found, flag as error (will trigger retry)

**Outputs:**
- Modified files on disk
- List of modified file paths
- Original SEARCH/REPLACE blocks (for rollback if needed)

**Error Modes:**
- Malformed SEARCH/REPLACE → Parser error → Retry in Phase 4
- SEARCH block not found in files → Not found error → Retry in Phase 4
- LLM timeout → Timeout error → Retry in Phase 4

---

### Phase 4: Incremental Verification (Syntax-Fast, Logic-Loop)

**Purpose:** Validate the patch using Go's compiler and test suite. Feed errors back to the LLM for self-correction.

**Design Choice: Two-Stage Validation**
- **Syntax fast-fail:** gofmt + golangci-lint catch ~80% of errors quickly
- **Logic loop:** go test runs only on modified packages, avoiding full suite hangs

**Mechanism:**

#### 4a. Syntax Check (Fast-Fail)
```
MAX_SYNTAX_RETRIES = 1  # Only one retry for syntax errors
```

1. Run `gofmt -w [modified_files]` → Auto-fix formatting
2. Run `golangci-lint run [modified_packages]` → Lint check
3. Capture stdout/stderr

**If passes:**
- Proceed to 4b (Logic Check)

**If fails:**
- Construct retry prompt:
  ```
  Your previous patch has lint/format errors:
  
  ERRORS:
  {linter_output}
  
  MODIFIED CODE:
  {current_file_content}
  
  ISSUE:
  {original_issue}
  
  Generate a corrected SEARCH/REPLACE block to fix these errors.
  ```
- Invoke Ollama again with retry prompt
- Apply new patch
- Loop back to 4a (attempt gofmt again)
- After MAX_SYNTAX_RETRIES attempts, if still failing: escalate to logic loop or abort

#### 4b. Logic Check (Test Loop)
```
MAX_LOGIC_RETRIES = 3
```

1. Identify modified packages from Phase 2
2. Run `go test -v [modified_packages]/...` → Test execution
3. Capture stdout/stderr and exit code

**If passes (exit code 0):**
- Proceed to Phase 5 (Finalization)

**If fails (non-zero exit code):**
- Extract failing test names and error messages
- Construct retry prompt:
  ```
  Your patch causes test failures:
  
  FAILING TESTS:
  {test_names}
  
  ERROR OUTPUT:
  {test_error_output}
  
  MODIFIED CODE:
  {current_file_content}
  
  RELEVANT TEST CODE:
  {test_code_from_test_file}
  
  Generate a corrected SEARCH/REPLACE block to fix the logic.
  ```
- Invoke Ollama again with retry prompt
- Apply new patch
- Loop back to 4b (attempt tests again)
- Track retry count; after MAX_LOGIC_RETRIES, proceed to Phase 5 with partial fix

#### 4c. Retry Decision Tree
```
Syntax Pass? ──NO──> Syntax Retries < MAX? ──YES──> Retry Syntax
            │                              └──NO──> Flag as "Unsolvable"
            │
            YES
            │
Test Pass?  ──NO──> Logic Retries < MAX? ──YES──> Retry Logic
            │                             └──NO──> Proceed (Partial Fix)
            │
            YES
            │
         Proceed to Phase 5
```

**Outputs:**
- Compilation/test status (pass/fail)
- If failed: Retry count and reason
- Modified files (verified or partial)

---

### Phase 5: Finalization & PR Generation

**Purpose:** Generate a final diff and human-readable PR summary.

**Mechanism:**

#### 5a. Diff Capture
1. Run `git diff HEAD` → Capture all changes since initial checkout
2. Save diff to file (e.g., `fix.patch`)
3. Parse diff to extract:
   - Files modified
   - Lines added/removed
   - Diff stat summary

#### 5b. PR Summary Generation (Ollama)
1. Construct PR summary prompt:
   ```
   You are a Go open-source maintainer reviewing a pull request.
   
   ORIGINAL ISSUE:
   {issue_text}
   
   CHANGES MADE:
   {git_diff}
   
   TEST RESULTS:
   - Syntax check: {syntax_status}
   - Unit tests: {test_status}
   
   INSTRUCTIONS:
   Generate a concise PR title (max 72 chars) and PR body (max 500 words) explaining:
   1. What the issue was
   2. Why this fix solves it
   3. What was changed (file-by-file)
   4. Any breaking changes or backwards compatibility concerns
   5. Test coverage
   
   Format:
   TITLE: {title}
   BODY: {body}
   ```
2. Invoke Ollama with this prompt
3. Parse response to extract title and body

#### 5c. Output Artifact
```
{
  "issue_id": "...",
  "status": "success" or "partial",
  "files_modified": [...],
  "diff": "... git diff ...",
  "pr_title": "...",
  "pr_body": "...",
  "test_results": {
    "syntax": "pass/fail",
    "tests": "pass/fail/skipped",
    "retry_count": N
  }
}
```

**Outputs:**
- PR title and body
- Final git diff
- Comprehensive summary JSON

---

### Phase 6: Cleanup & State Reset

**Purpose:** Leave the repository clean for the next issue.

**Mechanism:**
1. Execute `git reset --hard` → Discard all modifications
2. Execute `git clean -fd` → Remove untracked files
3. Delete temporary files (logs, temp diffs)
4. Log completion status

**Outputs:**
- Clean git tree
- All temporary files removed

---

## Design Choices

### 1. **Text-Based Retrieval (MVP) → AST-Aware (Future)**

**Choice:** Start with text-based file-level chunking.

**Rationale:**
- Go's AST parsing requires handling build tags, vendored deps, cgo → adds 2–3 weeks of complexity
- Prove the LLM can write valid patches when given good context first
- Lexical search (BM25) catches ~70% of issues without semantic overhead

**Trade-off:**
- Lexical search may miss subtle context (e.g., related functions in different packages)
- Upgrade to AST + vector embeddings once MVP works reliably

### 2. **Bounded ReAct Loop (MAX_RETRIES = 3)**

**Choice:** Hard cap on retries to prevent runaway execution.

**Rationale:**
- If the LLM can't fix a syntax error in 3 tries, the issue is likely out of scope for this system
- Prevents cascade failures where an LLM gets stuck in a loop chasing its own tail

**Trade-off:**
- Some fixable issues may be abandoned early
- Can be relaxed to 5–10 after stability is proven

### 3. **Syntax Fast-Fail → Logic Loop**

**Choice:** Run linters before tests to catch trivial errors early.

**Rationale:**
- Linting is 100ms; testing a package is 5–30 seconds
- Catch 80% of errors in the first 100ms, save time on the rest

**Trade-off:**
- Some logic errors won't be caught by linters (but will be by tests)
- Linters may have false positives (rare in golangci-lint)

### 4. **Ollama Integration (Local, Open-Source Models)**

**Choice:** Use Ollama to run local LLMs (Mistral, Llama, etc.) instead of cloud APIs.

**Rationale:**
- No API rate limits or costs
- No data leaves your machine
- Reproducible locally (no cloud latency variance)
- Suitable for testing during development

**Trade-off:**
- Lower quality than Claude/GPT-4 (Mistral 7B is ~70–80% as good as GPT-3.5)
- Requires 8–16 GB RAM to run a decent model
- Slower inference (~2–5 seconds per prompt vs. <1s for API)

**Upgrade Path:**
- Ollama → Claude API (claude-3-5-sonnet) for production runs
- Config file switch to swap models without code changes

### 5. **Isolated Package Testing (Not Full Suite)**

**Choice:** Run tests only for packages with modified files.

**Rationale:**
- gin's full test suite takes 30+ seconds; package-level tests run in 2–5 seconds
- Most issues are isolated to one or two packages

**Trade-off:**
- May miss integration test failures that span packages
- Mitigation: For future, add an optional "integration test" phase if package tests pass

### 6. **Git-Based State Management**

**Choice:** Use git reset + git clean for cleanup instead of manual file tracking.

**Rationale:**
- Git is the source of truth
- Simple, reliable, atomic operations
- No risk of leaving orphaned files

**Trade-off:**
- Requires git to be installed and available
- Assumes local repo is the source of truth (not a mirror)

---

## Ollama Integration

### Overview

Ollama is a local LLM runtime that allows you to run models like Mistral, Llama, and others without internet or cloud APIs. This system uses Ollama for two purposes:

1. **Code Generation (Phase 3):** Generate SEARCH/REPLACE patches
2. **PR Summarization (Phase 5):** Write PR titles and bodies

### Setup

#### Prerequisites
- Ollama installed: `https://ollama.ai`
- At least 8 GB RAM (16 GB recommended)
- macOS, Linux, or Windows with WSL

#### Installation & Model Pull
```bash
# Install Ollama (macOS / Linux)
curl https://ollama.ai/install.sh | sh

# Pull a model (Mistral 7B recommended for code)
ollama pull mistral

# Verify Ollama is running
curl http://localhost:11434/api/tags
```

### API Integration

#### Ollama API Endpoint
```
POST http://localhost:11434/api/generate
```

#### Request Format
```json
{
  "model": "mistral",
  "prompt": "Your prompt here",
  "stream": true,
  "temperature": 0.3,
  "top_p": 0.9,
  "top_k": 40
}
```

#### Response Format (Streaming)
```json
{
  "model": "mistral",
  "created_at": "2024-01-15T12:34:56.789Z",
  "response": "Here is my response...",
  "done": false
}
```

### Model Selection

**Recommended Models (in order of quality for Go code):**

| Model | Size | Quality | Speed | RAM | Notes |
|-------|------|---------|-------|-----|-------|
| mistral | 7B | Good | Fast | 8GB | Best balance, recommended for MVP |
| neural-chat | 7B | Good | Fast | 8GB | Fine-tuned for chat/code |
| codellama | 7B–34B | Excellent | Slow | 16GB+ | Specialized for code, slower |
| llama2 | 7B–70B | Good | Medium | 8–48GB | General purpose |

**MVP Recommendation:** Start with `mistral:7b`. If quality is insufficient, upgrade to `codellama:7b`.

### Temperature & Sampling

```python
# For code generation (want deterministic, low variance)
temperature = 0.3  # Low: precise, repeatable
top_p = 0.9        # Nucleus sampling: high focus
top_k = 40         # Limit vocabulary to top 40 tokens

# For PR summarization (can be slightly more creative)
temperature = 0.5
top_p = 0.95
top_k = 50
```

### Error Handling

**Ollama Connection Issues:**
```python
try:
    response = requests.post(
        "http://localhost:11434/api/generate",
        json=payload,
        timeout=30
    )
except requests.exceptions.ConnectionError:
    print("Ollama is not running. Start it with: ollama serve")
    exit(1)
```

**Model Not Loaded:**
```bash
# If you get "model not found", pull it first
ollama pull mistral
ollama serve  # Start Ollama server
```

### Token Counting

For MVP, estimate token usage (Ollama doesn't expose token counts):
- Rough heuristic: 1 token ≈ 4 characters
- Issue context: ~500 tokens
- Code chunks: ~2000 tokens
- Ollama response: ~500 tokens max
- **Total per request: ~3000 tokens** (well within limits)

---

## Error Handling & State Management

### State Machine

```
START
  │
  ├─> Phase 0 (Pre-flight) ──FAIL──> EXIT with error
  │                           │
  │                          OK
  ├─> Phase 1 (Indexing) ────FAIL──> EXIT with error
  │                           │
  │                          OK
  ├─> Phase 2 (Retrieval) ───FAIL──> EXIT (no context)
  │                           │
  │                          OK
  ├─> Phase 3 (LLM Gen) ─────FAIL──> Retry logic (see below)
  │                           │
  │                     VALID DIFF
  ├─> Phase 4a (Syntax) ─────FAIL──> Syntax Retry (MAX=1)
  │                           │
  │                          PASS
  ├─> Phase 4b (Tests) ──────FAIL──> Logic Retry (MAX=3)
  │                           │
  │                    PASS or TIMEOUT
  ├─> Phase 5 (Finalize) ────OK──> Output artifact
  │                           │
  │                          OK
  ├─> Phase 6 (Cleanup) ─────OK──> DONE
  │
  END
```

### Retry Logic (Phase 3 & 4)

**Phase 3 Retries (LLM Generation):**
- Max retries: 3
- Reasons: Malformed SEARCH/REPLACE, parsing errors, LLM timeout
- On retry: Simplify prompt, provide clearer instructions

**Phase 4a Retries (Syntax):**
- Max retries: 1 (linting errors are usually straightforward)
- Reason: Linter errors
- On retry: Feed linter output back to LLM

**Phase 4b Retries (Logic):**
- Max retries: 3
- Reason: Test failures
- On retry: Feed test output + test code back to LLM

### Rollback & Cleanup

**If any phase fails permanently:**
1. Capture error logs
2. Execute `git reset --hard` (discard all changes)
3. Execute `git clean -fd` (remove untracked files)
4. Log failure reason
5. Exit with status code and summary

**On successful completion:**
1. Capture `git diff` (final patch)
2. Generate PR summary
3. Output artifact
4. Cleanup (Phase 6)

### Logging

All operations logged to `logs/{issue_id}.log`:
- Timestamp
- Phase name
- Operation description
- Result (success/failure)
- Error messages (if any)
- Retry count

---

## Data Flow

### End-to-End Example

**Input:** GitHub Issue #1234 in gin-gonic/gin
```
Title: "Request context lost after middleware panic"
Description: "When a middleware panics, the request context is not properly cleaned up,
causing subsequent requests to fail. Fix in context.go around line 45."
```

**Phase 0: Pre-Flight**
```
→ Clone gin repository
→ Find commit that fixed #1234
→ Checkout parent commit
→ Verify go build works
✓ Ready
```

**Phase 1: Indexing**
```
→ Scan gin/ for .go files (384 files found)
→ Split into chunks (file-level for MVP)
→ Build keyword index
✓ Index built (384 chunks)
```

**Phase 2: Retrieval**
```
→ Extract keywords from issue: "context", "middleware", "panic", "cleanup"
→ Search index for matches: context.go (exact match), middleware.go (keyword match)
→ Retrieve:
   - context.go (full file, 400 lines)
   - context_test.go (full file, 200 lines)
   - middleware.go (full file, 150 lines)
→ Assemble context (total ~1500 tokens)
✓ Context assembled
```

**Phase 3: Code Modification**
```
→ Invoke Ollama with prompt:
   Issue + context.go + context_test.go + middleware.go
→ LLM response:
   ---
   SEARCH:
   func (c *Context) Panic(msg interface{}) {
       c.indexAborted = math.MaxInt8 / 2
       c.Writer.WriteHeader(http.StatusInternalServerError)
   }

   REPLACE:
   func (c *Context) Panic(msg interface{}) {
       c.indexAborted = math.MaxInt8 / 2
       c.mu.Lock()
       c.Keys = make(map[string]interface{})
       c.mu.Unlock()
       c.Writer.WriteHeader(http.StatusInternalServerError)
   }
   ---
→ Parse SEARCH/REPLACE block ✓
→ Apply to context.go ✓
✓ Patch applied
```

**Phase 4a: Syntax Check**
```
→ gofmt -w context.go ✓
→ golangci-lint run ./... ✓
✓ No syntax errors
```

**Phase 4b: Logic Check**
```
→ go test -v ./context_test.go ✓
→ go test -v ./middleware_test.go ✓
✓ All tests pass
```

**Phase 5: Finalization**
```
→ git diff HEAD:
   - context.go: 2 lines added, 0 removed
→ Invoke Ollama for PR summary:
   "TITLE: Fix context cleanup in Panic() to prevent context leaks
    BODY: This fix ensures that when a middleware panics,
    the request context is properly cleaned up..."
✓ PR summary generated
```

**Phase 6: Cleanup**
```
→ git reset --hard
→ git clean -fd
✓ Repository clean
```

**Output:**
```json
{
  "issue_id": "#1234",
  "status": "success",
  "files_modified": ["context.go"],
  "diff": "... (unified diff) ...",
  "pr_title": "Fix context cleanup in Panic() to prevent context leaks",
  "pr_body": "...",
  "test_results": {
    "syntax": "pass",
    "tests": "pass",
    "retry_count": 0
  }
}
```

---

## Correctness Properties

The system is correct when:

1. **Syntactic Validity:** All modified files pass `go build` and `gofmt`
2. **Linting Compliance:** All modified files pass `golangci-lint`
3. **Test Passage:** All tests for modified packages pass
4. **Minimal Changes:** Diff is surgical (no unnecessary rewrites)
5. **File Integrity:** Only mentioned files are modified; no unrelated changes
6. **Backwards Compatibility:** No breaking changes to public APIs (unless explicitly required)
7. **PR Summary Quality:** Title is <72 chars, body explains the change clearly

### Property-Based Testing (Future)

Once MVP is working, add property-based tests using Hypothesis or Go's `testing/quick`:
- **Property 1:** For any valid issue, system produces either a successful fix or explicit failure
- **Property 2:** No two runs produce conflicting diffs (idempotent)
- **Property 3:** Retry logic always produces either passing tests or explicit max-retry exit

---

## Testing Strategy

### MVP Testing (Phase 1)

**Test Harness:** Curated set of 5 historical gin issues with accepted PRs

1. **Issue #1:** Simple bug fix (1–2 file change)
2. **Issue #2:** Logic error fix (requires test understanding)
3. **Issue #3:** Performance improvement
4. **Issue #4:** Error handling fix
5. **Issue #5:** API improvement

For each issue:
- Run system against pre-fix commit
- Compare generated diff with accepted PR
- Metrics:
  - File match accuracy
  - Line-level diff similarity (Levenshtein distance)
  - Test pass rate
  - PR title/body quality (subjective)

### Validation Criteria

- **File Accuracy:** System identifies 90%+ of files modified in real PR ✓
- **Syntax Pass:** 100% of generated code is syntactically valid ✓
- **Test Pass:** 80%+ of test suites pass on first try ✓
- **PR Summary:** Clear, actionable summary (subjective review) ✓

---

## Implementation Roadmap

### Week 1: Foundations
- [ ] Repository scaffolding (Python project structure)
- [ ] Phase 0 (Pre-flight checks)
- [ ] Phase 1 (Text-based indexing)
- [ ] Ollama integration & model selection
- [ ] Logging & error handling

### Week 2: Retrieval & Code Gen
- [ ] Phase 2 (Lexical retrieval)
- [ ] Phase 3 (LLM code generation with SEARCH/REPLACE)
- [ ] Diff parser and file patching
- [ ] Initial testing with toy issues

### Week 3: Verification & Finalization
- [ ] Phase 4 (Syntax check + logic loop)
- [ ] Phase 5 (PR summary generation)
- [ ] Phase 6 (Cleanup)
- [ ] State management & rollback logic

### Week 4: Validation & Polish
- [ ] Test harness (5 historical gin issues)
- [ ] End-to-end testing
- [ ] Error case handling
- [ ] Documentation & README

### Future Enhancements
- [ ] AST-aware parsing (Phase 1 upgrade)
- [ ] Semantic search with embeddings (Phase 2 upgrade)
- [ ] Multi-file coordination (handle issues spanning files)
- [ ] Cloud API support (Claude, GPT-4)
- [ ] Web UI for issue submission and result viewing

---

## Technology Stack

| Component | Technology | Rationale |
|-----------|-----------|-----------|
| Language | Python 3.11+ | Rapid dev, LLM libraries, string handling |
| LLM Backend | Ollama | Local, open-source, reproducible |
| Retrieval | In-memory Dict + Regex | Simple, fast for MVP |
| VCS | Git (CLI) | Already in use, reliable |
| HTTP Client | requests | Standard, simple |
| Testing | pytest | Standard in Python ecosystem |
| Logging | Python logging | Built-in, configurable |
| Config | YAML or JSON | Human-readable |

---

## Success Metrics

**Phase 1 MVP Success (Threshold to move to production):**
- ✓ System produces syntactically valid Go code 100% of the time
- ✓ System passes its own generated tests 80%+ of the time on first attempt
- ✓ System identifies correct files in 90%+ of test cases
- ✓ PR summaries are clear and maintainer-friendly

**Phase 2 Optimization (After MVP):**
- ✓ Reduce average time per issue to <5 minutes
- ✓ Increase test pass rate to 95%+
- ✓ Reduce retry rate to <1 retry per 10 issues

---

## References & Resources

- **Ollama Docs:** https://ollama.ai/
- **Go Testing:** https://golang.org/pkg/testing/
- **Git Internals:** https://git-scm.com/book/en/v2
- **Gin Framework:** https://github.com/gin-gonic/gin
- **Structured Outputs (LLM):** Future: implement JSON schema validation