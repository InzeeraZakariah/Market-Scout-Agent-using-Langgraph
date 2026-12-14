# Talent Market Scout Agent using Langgraph

An AI-powered recruitment market research tool that collects real job postings, processes them, and generates a structured PDF report with salary statistics, skill demand, employer activity, and evidence-based hiring recommendations.

---

## Overview

The agent takes a recruiter's hiring requirements (role, location, experience, work mode, etc.), searches the Adzuna job board API for matching postings, analyses the data, and produces a downloadable PDF report. Two human-in-the-loop checkpoints pause the workflow to ask for recruiter input before proceeding.

---

## Features

- Pydantic-validated input with LLM-based semantic requirement checking
- Structured LangGraph workflow with persistent memory checkpointing
- Two human-in-the-loop interrupts (requirement clarification + search plan approval)
- Real job collection via the Adzuna API (up to 3 collection passes)
- Salary statistics: min, max, median, Q1, Q3, disclosure percentage
- Skill demand analysis across 60+ technical and soft skills
- Top employer identification
- LLM-generated market narrative, insights, recommendations, and hiring outlook
- Professional PDF report generated with ReportLab
- Gradio chat UI

---

## Project Structure

```
Market Scout Agent/
├── app.py                          # Gradio UI + workflow entry points
├── requirements.txt
├── .env.example                    # Required environment variable template
│
├── agents/
│   ├── input_requirement_checker.py   # LLM semantic validation of hiring request
│   ├── search_planner.py              # Job title variants + search query builder
│   └── market_analyzer.py             # LLM market narrative + report assembly
│
├── graph/
│   ├── state.py                    # LangGraph shared state (TalentMarketState)
│   ├── nodes.py                    # All workflow node functions
│   ├── routes.py                   # Conditional edge routing functions
│   └── graph.py                    # Graph construction and compilation
│
├── schema/
│   ├── input_schema.py             # HiringRequest Pydantic model
│   └── report_schema.py            # MarketAnalysisReport and sub-models
│
├── services/
│   ├── job_collector.py            # Adzuna API client + job normalisation
│   ├── data_processor.py           # Cleaning, deduplication, salary + skill analysis
│   └── report_generator.py         # ReportLab PDF generation
│
├── memory/
│   └── checkpointer.py             # LangGraph MemorySaver checkpointer
│
└── samples/
    ├── clear_request/              # Sample run with a fully specified request
    │   ├── input.json              # Input used
    │   └── brief.md                # Annotated walkthrough of that run
    └── ambiguous_request/          # Sample run where the LLM asked clarifying questions
        ├── input.json              # Original ambiguous input
        ├── clarification.md        # Questions asked + answers given
        └── brief.md                # Annotated walkthrough of that run
```

---

## How the LangGraph Workflow Works

LangGraph models the agent as a **directed graph** of nodes connected by edges. Each node is a Python function that reads from a shared `TypedDict` state and returns a dictionary of fields to update. The graph is compiled with a checkpointer so the full state is persisted between steps — this enables the workflow to pause, wait for human input, and resume exactly where it left off.

### The Shared State — `TalentMarketState`

Defined in [`graph/state.py`](graph/state.py). Every node reads and writes to this single dictionary. Fields include recruiter inputs, validation results, the search plan, collected job postings, processed data, the final report, and workflow tracking fields (`current_step`, `errors`, etc.).

### Nodes

Each node is a plain Python function in [`graph/nodes.py`](graph/nodes.py) with the signature:

```python
def some_node(state: Dict[str, Any]) -> Dict[str, Any]:
    ...
    return {"field_to_update": new_value, "current_step": "..."}
```

The returned dictionary is **merged** into the existing state — fields not returned are left unchanged.

| Node | File | What it does |
|---|---|---|
| `validate_request` | `graph/nodes.py` | Pydantic-validates the hiring request; calls the LLM requirement checker; uses `interrupt()` to pause and ask for corrections if the input is invalid or ambiguous |
| `create_search_plan` | `graph/nodes.py` | Calls `search_planner.create_search_plan()` to generate job title variants and search queries |
| `approve_search_plan` | `graph/nodes.py` | Uses `interrupt()` to pause and show the search plan to the recruiter; resumes once they approve or edit it |
| `collect_jobs` | `graph/nodes.py` | Calls the Adzuna API for one page of results per title variant; deduplicates; tracks attempt count |
| `process_data` | `graph/nodes.py` | Calls `data_processor.process_job_data()` to clean, deduplicate, filter by date, and compute salary + skill statistics |
| `market_analysis` | `graph/nodes.py` | Calls the LLM market analyzer to generate the structured `MarketAnalysisReport` |
| `generate_pdf` | `graph/nodes.py` | Calls `report_generator.generate_market_report_pdf()` and stores the file path in state |
| `collection_failure` | `graph/graph.py` | Appends an error and sets `collection_status = "failed"` when no postings could be collected |

### How `interrupt()` Works

`interrupt(value)` is a LangGraph primitive. When called inside a node, it:

1. **Saves the full state** to the checkpointer at the current point.
2. **Pauses execution** — the `invoke()` call returns with `__interrupt__` in the result containing the value passed to `interrupt()`.
3. **Waits** — the graph does nothing until the caller resumes it.
4. **Resumes** when `invoke(Command(resume=response), config=config)` is called with the same `thread_id`. The `interrupt()` call returns the `response` value and execution continues from the exact same line.

This is what powers the two human-in-the-loop checkpoints:

```
validate_request  →  interrupt({"type": "requirement_clarification", "questions": [...]})
                                        ↑ recruiter answers → resume
approve_search_plan  →  interrupt({"type": "search_plan_approval", "search_plan": {...}})
                                        ↑ recruiter approves → resume
```

### Edges and Routing

Edges connect nodes. **Conditional edges** call a routing function to decide which node to go to next:

```
START
  │
  ▼
validate_request ──(route_after_validation)──► create_search_plan
      ▲                                              │
      └──────────── (still invalid) ◄───────────────┘
                                                     │
                                              approve_search_plan
                                                     │
                               (route_after_approval)
                                    │            │
                               approved      not approved
                                    │            │
                                    ▼            ▼
                              collect_jobs  approve_search_plan
                                    │
                        (route_after_collection)
                          │         │         │
                     target     max          no
                    reached   attempts    postings
                          │    + some        │
                          ▼    postings      ▼
                     process_data     collection_failure
                          │                  │
                          ▼                  ▼
                   market_analysis          END
                          │
                          ▼
                     generate_pdf
                          │
                          ▼
                         END
```

Routing functions in [`graph/routes.py`](graph/routes.py) read state fields and return a string matching a node name:

```python
def route_after_collection(state) -> str:
    if state.get("enough_postings"):
        return "process_data"
    if state.get("search_attempts") >= 3:
        return "collection_failure" if state.get("unique_postings") == 0 else "process_data"
    return "collect_jobs"   # retry
```

### Checkpointing

[`memory/checkpointer.py`](memory/checkpointer.py) provides a `MemorySaver` instance. The graph is compiled with it:

```python
workflow.compile(checkpointer=get_checkpointer())
```

Every `invoke()` call with a `thread_id` saves the full state to memory. This means:
- State survives between the `start` and `resume` API calls.
- The graph can be interrupted and resumed any number of times on the same thread.
- The PDF download endpoint reads the final state by thread ID to retrieve the file path.

---

## Setup

### Prerequisites

- Python 3.10+
- A [Google AI Studio](https://aistudio.google.com/) API key (Gemini)
- An [Adzuna](https://developer.adzuna.com/) App ID and API Key

### Install

```bash
python -m venv .venv
.venv\Scripts\activate        # Windows
pip install -r requirements.txt
```

### Environment Variables

Create a `.env` file in the project root:

```env
GEMINI_API_KEY=your_gemini_api_key
ADZUNA_APP_ID=your_adzuna_app_id
ADZUNA_API_KEY=your_adzuna_api_key
```

---

## Running

```bash
python app.py
```

Open `http://127.0.0.1:7860` in your browser.

---

## Workflow Usage (UI)

1. Fill in **Job Role** and **Location** (required). All other fields are optional.
2. Click **Start Market Research**.
3. If the LLM finds the request ambiguous, it will ask clarification questions. Answer them in the response box and click **Submit Response**.
4. Review the proposed search plan shown in the chat. Type `yes` / `approve` / `ok` to proceed, or type feedback to revise it.
5. The agent collects job postings (up to 3 passes × all title variants), processes the data, runs the LLM analysis, and generates the PDF.
6. Download the report from the **Download Market Research Report** file widget.

---

## Report Contents

| Section | Contents |
|---|---|
| Executive Summary | 2–3 sentence overview + posting counts |
| Job Demand Analysis | Demand summary + top hiring companies |
| Compensation Analysis | Min / max / median / Q1 / Q3 salary + disclosure rate |
| Skills Demand Analysis | Technical and soft skill frequency tables |
| Market Insights | Evidence-based findings with confidence levels |
| Hiring Recommendations | Suggested title, salary range, essential/desirable skills, strategy |
| Hiring Outlook | Favourable / Competitive / Hard to fill + rationale |
| Research Methodology | Assumptions, limitations, search attempts, duplicates removed |

---

## Sample Runs

The [`samples/`](samples/) folder contains two annotated example runs:

| Folder | Description |
|---|---|
| [`samples/clear_request/`](samples/clear_request/) | A fully specified request that proceeds straight through without clarification |
| [`samples/ambiguous_request/`](samples/ambiguous_request/) | A vague role input that triggers the LLM clarification interrupt, with questions asked and answered before the workflow resumes |

Each sample includes an `input.json` (the exact request submitted) and a `brief.md` (step-by-step walkthrough of that run). The ambiguous sample also includes `clarification.md` with the questions and answers exchanged.

---

## Dependencies

| Package | Purpose |
|---|---|
| `langgraph` | Workflow graph, state management, interrupts, checkpointing |
| `langchain-google-genai` | Gemini LLM integration |
| `langchain-core` | Prompt templates, structured output |
| `gradio` | Chat UI |
| `pydantic` | Input and output schema validation |
| `reportlab` | PDF generation |
| `pandas` | Salary statistics |
| `requests` | Adzuna API HTTP client |
| `python-dotenv` | Environment variable loading |
