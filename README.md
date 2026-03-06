# Gap Analysis Tool

Automated spec-vs-implementation gap analysis with remediation planning. Parses specification documents, scans codebases, compares the two to find missing/incomplete/incorrect features, and generates prioritized remediation plans.

## Quick Start

```bash
pip install -e .
gap-analysis spec.md ./src --name my-project
gap-analysis spec.md ./src --format json
```

## Architecture

```mermaid
graph TD
    A[Spec Document] --> B[Requirement Parser]
    B --> C[Requirements List]
    D[Codebase] --> E[Code Scanner]
    E --> F[File Index]
    C & F --> G[Gap Analyzer]
    G --> H[Findings]
    H --> I[Remediation Planner]
    I --> J[Prioritized Plan]
    J --> K[Report]
```

## Usage

```python
from gap_analysis_tool.core import run_analysis, format_report

report = run_analysis(
    spec_content=open("spec.md").read(),
    codebase_path="./src",
    spec_name="admin-panel",
)
print(f"Gap rate: {report.gap_rate:.1f}%")
print(format_report(report))
```

## Gap Types

| Status | Meaning |
|--------|---------|
| IMPLEMENTED | Requirement fully covered |
| PARTIAL | Some keywords found, incomplete coverage |
| MISSING | No evidence of implementation |
| INCORRECT | Implementation doesn't match spec |

## Part of Agentic Development Series

Post 58 of "Agentic Development: 21 Lessons from 8,481 AI Coding Sessions" by Nick Krzemienski.
