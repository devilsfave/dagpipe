<img width="100%" src="https://capsule-render.vercel.app/api?type=waving&color=0:0d1117,50:161b22,100:00d9ff&height=120&section=header"/>

<div align="center">

<img src="assets/logo.png" alt="DagPipe Logo" width="160" />

# DagPipe

Python tools for running multi-step language model workflows.

<p>
  <img src="https://github.com/devilsfave/dagpipe/actions/workflows/test.yml/badge.svg" alt="Tests" />
  <img src="https://github.com/devilsfave/dagpipe/actions/workflows/security.yml/badge.svg" alt="Security Audit" />
  <img src="https://img.shields.io/pypi/v/dagpipe-core?color=FF4500&style=flat-square" alt="PyPI Version" />
  <img src="https://img.shields.io/pypi/pyversions/dagpipe-core?style=flat-square&logo=python&logoColor=white" alt="Python" />
  <img src="https://img.shields.io/github/license/devilsfave/dagpipe?style=flat-square&color=00d9ff" alt="License" />
  <img src="https://img.shields.io/badge/MCP-Live-00d9ff?style=flat-square" alt="MCP" />
  <img src="https://img.shields.io/badge/Smithery-Listed-FF4500?style=flat-square" alt="Smithery" />
  <a href="https://www.bestpractices.dev/projects/12089"><img src="https://www.bestpractices.dev/projects/12089/badge" alt="OpenSSF Best Practices" /></a>
</p>

### File-based checkpoints, schema validation and model routing

<!-- mcp-name: io.github.devilsfave/dagpipe -->

</div>

---

## How recovery works

DagPipe checkpoints successful node outputs before the next node executes. With unchanged inputs and valid checkpoints, a restart can restore nodes that completed before the failure. External side effects may be repeated if a node is interrupted before its checkpoint is saved.

```
Pipeline: research → outline → draft → edit → publish
                                  ↑
                            crashed here

Re-run → research ✓ (restored) → outline ✓ (restored) → draft (re-runs) → ...
```

The default checkpoint backend uses local files. Model calls may incur charges under your provider’s plan.

---

## Install

```bash
pip install dagpipe-core
```

**Requirements:** Python 3.12+ · `pydantic >= 2.0` · `pyyaml` · A free [Groq API key](https://console.groq.com/keys) (no credit card)

---

## Three Ways to Use DagPipe

**Python library**
```bash
pip install dagpipe-core
```

**Pipeline generator**: download a Python project from a workflow description. Review and test the generated code before using it.
[👉 Pipeline Generator on Apify ($0.05/run)](https://apify.com/gastronomic_desk/pipeline-generator)

**For AI agents and IDE users**: connect directly via MCP. Use DagPipe from Claude Desktop, Cursor, Windsurf, or any MCP-compatible client without writing any code:
[👉 DagPipe Generator MCP on Smithery](https://smithery.ai/server/gastronomic-desk/dagpipe-generator)

The generator can include checkpointing, validation and model routing. Check external actions for duplicate effects before enabling retries.

---

## Why DagPipe?

<div align="center">

| Task | DagPipe behavior |
|---|---|
| Resume a workflow | Restore valid saved outputs when restarting with unchanged inputs |
| Choose a model | Route calls using configured complexity thresholds |
| Handle malformed JSON | Validate against a schema and retry within configured limits |
| Use multiple providers | Supply compatible model functions |
| Order steps | Resolve dependencies in a directed acyclic graph |
| Check output values | Apply user-defined assertions |

</div>

---

## Changes in the v0.2.4 source tree

- Rebuild inconsistent checkpoint sets before execution, including stale upstream results.
- Write checkpoints atomically and reject unsafe or duplicate node identifiers.
- Ship an installable local stdio MCP server for MCP clients.
- Migrate Groq defaults to GPT-OSS 20B and 120B; actual quotas depend on your provider plan.

### Local MCP installation (v0.2.4)

Install the package in your Python environment, then configure a local MCP client
to run `dagpipe-mcp` (or `python -m dagpipe.mcp_server`). For example:

```json
{
  "mcpServers": {
    "dagpipe": {
      "command": "dagpipe-mcp",
      "env": {
        "GROQ_API_KEY": "YOUR_API_KEY",
        "DAGPIPE_GROQ_MODEL": "openai/gpt-oss-120b"
      }
    }
  }
}
```

Use the full executable path if your desktop client does not inherit PATH.
Keep credentials private and inspect generated Python before running it.
Use a separate checkpoint directory or `fresh=True` when changing workflow inputs.
Node IDs must be unique and must not contain path separators, reserved suffixes, or collide with initial-state keys.
The generator writes its ZIP to a local temporary directory, not a cloud storage service.

## What's New in v0.2.3

**v0.2.3** adds the official MCP Registry metadata and identifier to the package repository, enabling one-click discovery on the official MCP Registry.

---

## What's New in v0.2.2

**v0.2.2** improves PyPI discoverability with optimized metadata, a clearer project description, and enhanced AI agent categorization.

---

## What's New in v0.2.1

**v0.2.1** brings crucial generator reliability fixes and a highly requested DX feature:

- **`verbose=True` Output**: Pass `verbose=True` to the `PipelineOrchestrator` to get real-time, per-node CLI progress updates with execution times, node descriptions, and running costs.
- **Generator Core Fixes**: The MCP and Apify generator prompts now specify the `model=None` positional argument, describe YAML topological dependency key lookups (`DEPENDENCY_NODE_ID`), and support native `.csv`, `.xml`, `.html`, and `.md` save nodes out of the box.

---

## What's New in v0.2.0

**v0.2.0** was a significant architectural upgrade. All features are opt-in and fully backwards compatible, meaning existing v0.1.x pipelines run without changes.

### Smart Model Router
The router automatically selects which AI model to use based on task complexity. Simple tasks go to fast, free models. Hard tasks escalate to more capable models. If a model fails or rate-limits, it tries the next one, automatically.

```python
router = ModelRouter(
    low_complexity_fn=gemini_flash,   low_label="gemini_flash",
    high_complexity_fn=llama33_70b,   high_label="llama_70b",
    fallback_fn=gemini_flash,         fallback_label="fallback",
    complexity_threshold=0.6,
)
```

### Live Model Registry
A self-maintaining database of free-tier model availability and pricing. Refreshes every 24 hours automatically. If a model goes offline, the registry marks it unavailable and the router stops routing to it, without any manual intervention.

### Semantic Output Assertions
Beyond schema validation, nodes can declare semantic rules. If the LLM returns structurally valid but logically wrong data, the assertion catches it and forces self-correction:

```python
DAGNode(
    id="revenue",
    fn_name="calculate_revenue",
    assert_fn=lambda out: 0 < out.get("revenue", 0) < 1e12,
    assert_message="Revenue must be a realistic positive number",
)
```

### Context Isolation
Nodes only receive outputs from their declared dependencies. A node processing untrusted web data cannot access credentials or outputs from unrelated pipeline branches.

### Dead Letter Queue
When a node exhausts all retries, DagPipe saves the complete failure context to `.dagpipe/checkpoints/{node_id}.failed.json`, including what was passed in, what error occurred, and instructions for manual correction. No failure context is ever lost.

### Pluggable Checkpoint Backends
Swap out filesystem storage for Redis, S3, or any custom backend by implementing the `CheckpointStorage` protocol.

---

## Quickstart

```python
from pathlib import Path
from dagpipe.dag import PipelineOrchestrator, DAGNode, FilesystemCheckpoint
from dagpipe.router import ModelRouter
from dagpipe.constrained import constrained_generate

# 1. Define your node functions
def research(context, model):
    prompt = [{"role": "user", "content": f"Research: {context['topic']}"}]
    return {"summary": model(prompt)}

def write_draft(context, model):
    summary = context["research"]["summary"]
    prompt = [{"role": "user", "content": f"Write an article based on: {summary}"}]
    return {"draft": model(prompt)}

def publish(context, model):
    print(f"Publishing: {context['write_draft']['draft'][:100]}...")
    return {"status": "published"}


# 2. Wire your LLM providers (any Python callable works)
import groq
from google.genai import Client

groq_client = groq.Groq()
def llama33_70b(messages):
    return groq_client.chat.completions.create(
        model="openai/gpt-oss-120b", messages=messages
    ).choices[0].message.content

gemini_client = Client()
def gemini_flash(messages):
    return gemini_client.models.generate_content(
        model="gemini-2.5-flash", contents=messages[0]["content"]
    ).text


# 3. Build the router
router = ModelRouter(
    low_complexity_fn=gemini_flash,  low_label="gemini_flash",
    high_complexity_fn=llama33_70b,  high_label="llama_70b",
    fallback_fn=gemini_flash,        fallback_label="fallback",
    complexity_threshold=0.6,
)


# 4. Define the DAG
nodes = [
    DAGNode(id="research",    fn_name="research",    complexity=0.4),
    DAGNode(id="write_draft", fn_name="write_draft", complexity=0.7,
            depends_on=["research"]),
    DAGNode(id="publish",     fn_name="publish",
            depends_on=["write_draft"], is_deterministic=True),
]


# 5. Run it
orchestrator = PipelineOrchestrator(
    nodes=nodes,
    node_registry={
        "research":    research,
        "write_draft": write_draft,
        "publish":     publish,
    },
    router=router,
    checkpoint_backend=FilesystemCheckpoint(Path(".dagpipe/checkpoints")),
    max_retries=3,
    on_node_complete=lambda node_id, result, duration:
        print(f"  ✓ {node_id} ({duration:.1f}s)"),
)

result = orchestrator.run(initial_state={"topic": "AI in African fintech"})
```

**Crash mid-run?** Re-run with the same inputs and checkpoint directory. DagPipe skips nodes with valid, saved checkpoints. A node that performed an external action but did not save its result may execute again.

### External writes and the checkpoint boundary

A checkpoint is a record of a node output, not an atomic transaction with an external system. For example, if a node posts an invoice to a ledger and the process exits before saving the checkpoint, resuming can post the same invoice again. Retrying an exception can also repeat side effects. Use a stable business operation key (not a pipeline run ID) and atomic deduplication in the destination system. Handle conflicting payloads for a reused key explicitly; merely storing a key in a DagPipe checkpoint cannot close the gap.

An offline regression experiment at [tests/test_invoice_recovery.py](tests/test_invoice_recovery.py) exercises the public `PipelineOrchestrator.run()` API with a mocked invoice extractor, a local SQLite fake ledger and real filesystem checkpoints. A final node reconciles the posted result against the expected invoice ID and amount. Separate worker processes exit abruptly using `os._exit` before the ledger write, after its transaction commits but before checkpoint save, or immediately after checkpoint save. Recovery starts a new process with the same ledger and checkpoint directory; the scratch baseline calls `run(fresh=True)`.

Reproduce from a source checkout after installing the development dependencies:

```bash
python -m pytest -q -s tests/test_invoice_recovery.py
```

Measured on Python 3.12 against commit `7069ce30540e777f3e53167601269e01f3120f75` (source version 0.2.4):

| Failure point | Recovery | Attempted | Accepted | Duplicate attempts | Replayed nodes | Output correct | Ledger correct |
|---|---|---:|---:|---:|---|---|---|
| None | Uninterrupted | 1 | 1 | 0 | None | Yes | Yes |
| Before write | Scratch | 1 | 1 | 0 | extract, post | Yes | Yes |
| Before write | Resume | 1 | 1 | 0 | post | Yes | Yes |
| Before write | Resume + operation key | 1 | 1 | 0 | post | Yes | Yes |
| After write, before checkpoint | Scratch | 2 | 2 | 1 | extract, post | Yes | No |
| After write, before checkpoint | Resume | 2 | 2 | 1 | post | Yes | No |
| After write, before checkpoint | Resume + operation key | 2 | 1 | 1 | post | Yes | Yes |
| After checkpoint | Scratch | 2 | 2 | 1 | extract, post | Yes | No |
| After checkpoint | Resume | 1 | 1 | 0 | None | Yes | Yes |
| After checkpoint | Resume + operation key | 1 | 1 | 0 | None | Yes | Yes |

Attempts and accepted writes are cumulative across both processes. Duplicate attempts count repeated posts for the same synthetic invoice, whether accepted or rejected. Replayed nodes executed both before and after interruption; a node run for the first time after recovery is not a replay. Output correctness compares the complete recovered state to the uninterrupted run, while ledger correctness requires exactly one accepted invoice with the expected amount. This distinction matters: every recovered pipeline output matched the baseline, even when the ledger contained a duplicate.

In this fixture, destination-side uniqueness prevents the duplicate effect, not the duplicate attempt. This is one invoice, one interruption, one sequential workflow, fixed mocked model output and a local database; it does not measure provider reliability, concurrent writes, power loss, network ambiguity, or exactly-once guarantees for arbitrary side effects.

---

## How It Works

```
Your Tasks (YAML or Python list of DAGNodes)
                    │
                    ▼
         ┌──────────────────┐
         │  Topological     │  resolves execution order,
         │  Sort            │  detects cycles before running
         └────────┬─────────┘
                  │
        ┌─────────▼──────────┐
        │  Checkpoint        │  restores any completed nodes
        │  Restore           │  from previous runs
        └─────────┬──────────┘
                  │
          ┌───────▼────────┐
          │  For each node │◄─────────────────────────┐
          └───────┬────────┘                          │
                  │                                   │
        ┌─────────▼──────────┐    ┌────────────────┐  │
        │  ModelRouter       │───▶│ low / high /   │  │
        │  (complexity score)│    │ fallback fn    │  │
        └─────────┬──────────┘    └────────────────┘  │
                  │                                   │
        ┌─────────▼──────────┐                        │
        │  Constrained       │  forces valid output   │
        │  Generator         │  retries on failure    │
        └─────────┬──────────┘                        │
                  │                                   │
        ┌─────────▼──────────┐                        │
        │  Checkpoint Save   │  writes result to disk │
        └─────────┬──────────┘                        │
                  │                                   │
          crash here = resume from ✓            next node
```

---

## 📦 Core Modules

### `dagpipe.dag`: The Orchestrator
The central engine. Loads a DAG from a Python list or YAML file, sorts nodes by dependency, and executes them with checkpointing and retry.

```python
from dagpipe.dag import PipelineOrchestrator, DAGNode, load_dag

# Load from YAML
nodes = load_dag(Path("my_pipeline.yaml"))

# Or define in Python
nodes = [DAGNode(id="step_a", fn_name="fn_a", complexity=0.3)]
```

### `dagpipe.checkpoints`: Crash Recovery
Saves node output to disk after successful execution. On resume, nodes with valid saved checkpoints are skipped. This does not make external writes transactional with checkpoint storage (see [external writes and the checkpoint boundary](#external-writes-and-the-checkpoint-boundary)).

> **New in v0.2.0:** the `CheckpointStorage` Protocol, allowing you to swap the default filesystem backend for Redis, S3, or any custom store:

```python
from dagpipe.dag import CheckpointStorage

class RedisCheckpoint(CheckpointStorage):
    def save(self, id: str, data: dict): redis_client.set(id, json.dumps(data))
    def load(self, id: str): return json.loads(redis_client.get(id) or "null")
    def exists(self, id: str): return redis_client.exists(id) > 0
    def clear(self): redis_client.flushdb()
```

*(Note: passing `checkpoint_dir` directly to the Orchestrator is deprecated in v0.2.0. Use `checkpoint_backend=FilesystemCheckpoint(path)` instead.)*

### `dagpipe.router`: Intelligent Model Selection
Routes tasks to the cheapest model that can handle them. Tracks rate limit budgets and escalates on retry.

```python
from dagpipe.router import ModelRouter, classify_complexity

score = classify_complexity("implement OAuth authentication", token_count=1200)
# → 0.8 (high complexity, triggers high_complexity_fn)

router = ModelRouter(
    low_complexity_fn=cheap_model,   low_label="7b",
    high_complexity_fn=smart_model,  high_label="70b",
    fallback_fn=backup_model,        fallback_label="backup",
)
fn, label = router.route(complexity=0.8)
```

### `dagpipe.constrained`: Structured output validation
Validate model responses against a Pydantic schema and retry with feedback. Retries can be exhausted, and a valid response can still contain factual errors.

```python
from pydantic import BaseModel
from dagpipe.constrained import constrained_generate

class ArticleOutput(BaseModel):
    title: str
    body: str
    word_count: int

result = constrained_generate(
    messages=[{"role": "user", "content": "Write a short article about AI."}],
    schema=ArticleOutput,
    llm_call_fn=my_llm,
    max_retries=3,
)
# result is a validated ArticleOutput instance, every time
```

### `dagpipe.registry`: Live Model Registry *(New in v0.2.0)*
Self-maintaining database of model availability and pricing. Refreshes every 24 hours. If a model goes offline, the registry marks it unavailable automatically.

```python
from dagpipe.registry import ModelRegistry

registry = ModelRegistry()
available = registry.list_available()   # live model list
cost = registry.get_cost("openai/gpt-oss-120b")  # per-token pricing
```

---

## 📝 YAML Pipeline Definition

```yaml
# my_pipeline.yaml
nodes:
  - id: research
    fn: research_fn
    complexity: 0.4
  - id: summarize
    fn: summarize_fn
    depends_on: [research]
    complexity: 0.5
  - id: publish
    fn: publish_fn
    depends_on: [summarize]
    is_deterministic: true
```

---

## Model providers and costs

Configure compatible functions for `low_complexity_fn`, `high_complexity_fn` and `fallback_fn`. Check current pricing and rate limits with your provider before running a workflow. Retries may incur additional charges.

---

## 🔌 MCP Server

The MCP server lets compatible clients generate pipeline code from a workflow description.

**Live endpoint:**
```
https://gastronomic-desk--dagpipe-generator-mcp.apify.actor/mcp
```

**Listed on Smithery:**
https://smithery.ai/server/gastronomic-desk/dagpipe-generator

### Connect via Claude Desktop

Add to your `claude_desktop_config.json`:

```json
{
  "mcpServers": {
    "dagpipe-generator": {
      "url": "https://gastronomic-desk--dagpipe-generator-mcp.apify.actor/mcp?groqApiKey=YOUR_GROQ_KEY",
      "transport": "streamable-http"
    }
  }
}
```

### Connect via Cursor / Windsurf

```json
{
  "dagpipe-generator": {
    "url": "https://gastronomic-desk--dagpipe-generator-mcp.apify.actor/mcp?groqApiKey=YOUR_GROQ_KEY",
    "transport": "streamable-http"
  }
}
```

> Get your free Groq API key at [console.groq.com/keys](https://console.groq.com/keys). Takes 2 minutes, no credit card required.

### Run Locally (stdio transport)

```bash
git clone https://github.com/devilsfave/dagpipe
cd dagpipe
pip install -r servers/dagpipe-generator/requirements.txt
export GROQ_API_KEY=your_key_here
python servers/dagpipe-generator/server.py
```

---

## 🔒 Security Architecture

### Static Execution Graph
DagPipe pipelines cannot self-modify. The graph is declared in YAML before runtime. No LLM call can add, remove, or reorder nodes. This makes DagPipe safe to run on sensitive data, unlike agent frameworks where the LLM decides what executes next.

### Semantic Output Contracts *(v0.2.0+)*
Beyond schema validation, nodes can declare semantic assertions. Structurally valid but logically wrong data is caught, injected back into the retry prompt, and forced to self-correct:

```python
DAGNode(
    id="revenue",
    fn_name="calculate_revenue",
    assert_fn=lambda out: 0 < out.get("revenue", 0) < 1e12,
    assert_message="Revenue must be a realistic positive number",
)
```

### Context Isolation *(v0.2.0+)*
Nodes only receive outputs from their declared dependencies. A node processing untrusted web data cannot access API keys, credentials, or outputs from unrelated pipeline branches.

### Dead Letter Queue *(v0.2.0+)*
When a node fails after all retries, DagPipe saves the full failure context to `.dagpipe/checkpoints/{node_id}.failed.json`, including the context passed in, the last error, and instructions for manual correction. No failure context is ever lost.

---

## 🛒 Templates & Ecosystem

Ready-to-run pipeline packages built on DagPipe. Download, drop in your API key, and run.

| Template | Description | Link |
|---|---|---|
| **DagPipe Generator MCP** | 🔌 Connect from any AI IDE | [Smithery →](https://smithery.ai/server/gastronomic-desk/dagpipe-generator) |
| **Content Pipeline** | Research, draft, edit, SEO-optimize blog posts on Groq's free tier | [Get it →](https://dagpipe.lemonsqueezy.com/checkout/buy/8877121e-5ad7-415f-b3e0-192b583ebfcd) |

### 🎭 Apify Actors

| Actor | Purpose | Link |
|---|---|---|
| **Pipeline Generator** | 🌟 The flagship workflow architect | [Apify Store →](https://apify.com/gastronomic_desk/pipeline-generator) |
| **Structured Extract** | Multi-model (Groq/Gemini/Ollama) data extractor | [Apify Store →](https://apify.com/gastronomic_desk/structured-extract) |
| **E-Commerce Extractor** | Specialized price and product data extraction | [Apify Store →](https://apify.com/gastronomic_desk/ecommerce-price-extractor) |

More templates coming. Have a use case? [Open an issue.](https://github.com/devilsfave/dagpipe/issues)

---

## 📊 Project Status

```
Phase 1: Core Library + Checkpointing   ████████████████████  COMPLETE (v0.1.0)
Phase 2: PyPI + Templates + Actors      ████████████████████  COMPLETE (v0.1.0)
Phase 3: V2 - Router + Registry + MCP   ████████████████████  COMPLETE (v0.2.3)
Phase 4: Parallel Execution (asyncio)   ░░░░░░░░░░░░░░░░░░░░  ROADMAP  (v0.3.0)
```

**Tests:** run `python -m pytest tests/` to verify the current checkout.

---

## ❓ FAQ

<details>
<summary><b>Click to expand</b></summary>

**What does DagPipe save?**

The default backend saves successful node outputs as JSON files. You can inspect them with a text editor.

**Why not just wrap my pipeline in a try/except and restart manually?**

A `try/except` block handles an exception. A saved checkpoint lets you reuse completed work across processes. If a step writes to another system, make that operation safe to repeat.

**Can I use this with OpenAI, Anthropic, or any other provider?**

Yes. Any Python function that takes a list of messages and returns a string works as a model function. OpenAI, Anthropic, Cohere, a local Ollama call, or a mock function for testing: if it is callable, DagPipe can route to it.

**Does DagPipe store my checkpoint data anywhere online?**

The default backend stores checkpoints locally. Custom storage backends and model providers may transmit data externally. Review what each node sends and where its output is stored.

**How does the router work without using an LLM?**

Using an LLM to route an LLM is too expensive. The router uses pure Python heuristics, such as keyword matching and token count thresholds, to estimate cognitive complexity. If the task scores below your threshold, it routes to your `low_complexity_fn`. Above it, it routes to your `high_complexity_fn`.

**What happens if the schema validator keeps failing?**

The `PipelineOrchestrator` respects the `max_retries` parameter. If a node exhausts its retry budget, DagPipe halts and raises a `RuntimeError`. Because of checkpointing, you can adjust the prompt or schema and restart without losing any previously completed work.

**Does this support parallel or async execution?**

Not yet. `v0.2.x` executes nodes sequentially. Full `asyncio` support for concurrent execution of independent nodes is on the roadmap for `v0.3.0`. The focus of v0.2.0 is crash resilience, smart routing, and state persistence.

**How do I use DagPipe from Claude Desktop or Cursor?**

Install the MCP server from Smithery at [smithery.ai/server/gastronomic-desk/dagpipe-generator](https://smithery.ai/server/gastronomic-desk/dagpipe-generator). You will need a free Groq API key from [console.groq.com/keys](https://console.groq.com/keys). Once connected, type "Generate a pipeline that does X" in your AI chat and receive a deployable ZIP in seconds.

**Does this work if my pipeline was built with an AI coding tool?**

Yes. DagPipe does not care how your node functions were written. Whether you wrote them by hand, with GitHub Copilot, or with a vibe coding tool, the checkpointing, validation, and routing work the same way. If the pipeline crashes, DagPipe picks up from the last successful node regardless of how the code was produced.

</details>

---

## 🤝 Contributing

Issues and PRs are welcome. If you find a bug, open an issue with the error output and your Python version. If you want to add a feature, open an issue first so we can agree on the design before any code is written.

---

<details>
<summary>Python and MCP quick reference</summary>

**Quick install and usage:**

```bash
pip install dagpipe-core
```

```python
from dagpipe.dag import PipelineOrchestrator, DAGNode, load_dag
from dagpipe.router import ModelRouter
from dagpipe.constrained import constrained_generate
from dagpipe.registry import ModelRegistry

# Checkpoints saved to .dagpipe/checkpoints/{node_id}.json
# Re-run after crash: only valid saved outputs can be reused
orch = PipelineOrchestrator(nodes=nodes, node_registry=registry, router=router, verbose=True)
state, run = orch.run(initial_state={"input": "your data"})
```

**What each module does:**
- `dagpipe.dag`: orchestrator, checkpointing, crash recovery, telemetry
- `dagpipe.router`: routes tasks by complexity score
- `dagpipe.constrained`: wraps LLM calls with Pydantic validation and auto-retry
- `dagpipe.registry`: validates model availability at startup, warns on retired models

**MCP Server:** https://smithery.ai/servers/gastronomic-desk/dagpipe-generator

**Glama MCP Server:** https://glama.ai/mcp/servers/devilsfave/dagpipe [![dagpipe MCP server](https://glama.ai/mcp/servers/devilsfave/dagpipe/badges/score.svg)](https://glama.ai/mcp/servers/devilsfave/dagpipe)

**Pipeline Generator (Apify):** https://apify.com/gastronomic_desk/pipeline-generator

</details>

## 📄 License

MIT: built for the global developer community.

---

<div align="center">
  <img src="https://quotes-github-readme.vercel.app/api?type=horizontal&theme=algolia" alt="Dev Quote"/>
</div>

<p align="center">
  Built by <a href="https://github.com/devilsfave">@devilsfave</a>
</p>

<img width="100%" src="https://capsule-render.vercel.app/api?type=waving&color=0:0d1117,50:161b22,100:00d9ff&height=120&section=footer"/>

