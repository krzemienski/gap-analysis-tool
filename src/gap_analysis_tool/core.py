"""Gap Analysis Tool — Automated spec-vs-implementation discrepancy detection.

Parses specification documents to extract requirements, scans codebases to
detect implementations, compares the two to find gaps (missing, incomplete,
or incorrect features), and generates prioritized remediation plans.
"""

from __future__ import annotations

import re
import json
import fnmatch
from dataclasses import dataclass
from datetime import datetime, timezone
from enum import Enum
from pathlib import Path
from typing import Any, Optional


class RequirementStatus(Enum):
    IMPLEMENTED = "implemented"
    PARTIAL = "partial"
    MISSING = "missing"
    INCORRECT = "incorrect"
    UNKNOWN = "unknown"


class Priority(Enum):
    CRITICAL = "critical"
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"


class RequirementType(Enum):
    FUNCTIONAL = "functional"
    NON_FUNCTIONAL = "non_functional"
    UI = "ui"
    API = "api"
    DATA = "data"
    SECURITY = "security"
    PERFORMANCE = "performance"


@dataclass(frozen=True)
class Requirement:
    req_id: str
    title: str
    description: str
    req_type: RequirementType = RequirementType.FUNCTIONAL
    priority: Priority = Priority.MEDIUM
    acceptance_criteria: tuple[str, ...] = ()
    keywords: tuple[str, ...] = ()
    section: str = ""

    def to_dict(self) -> dict:
        return {
            "req_id": self.req_id,
            "title": self.title,
            "description": self.description,
            "type": self.req_type.value,
            "priority": self.priority.value,
            "acceptance_criteria": list(self.acceptance_criteria),
            "keywords": list(self.keywords),
        }


@dataclass(frozen=True)
class ImplementationEvidence:
    file_path: str
    line_number: Optional[int] = None
    matched_keyword: str = ""
    snippet: str = ""
    confidence: float = 0.0


@dataclass(frozen=True)
class GapFinding:
    requirement: Requirement
    status: RequirementStatus
    evidence: tuple[ImplementationEvidence, ...] = ()
    coverage_score: float = 0.0
    notes: str = ""

    @property
    def is_gap(self) -> bool:
        return self.status in (RequirementStatus.MISSING, RequirementStatus.PARTIAL, RequirementStatus.INCORRECT)

    def to_dict(self) -> dict:
        return {
            "req_id": self.requirement.req_id,
            "title": self.requirement.title,
            "status": self.status.value,
            "priority": self.requirement.priority.value,
            "coverage_score": round(self.coverage_score, 2),
            "evidence_count": len(self.evidence),
            "notes": self.notes,
        }


@dataclass(frozen=True)
class RemediationStep:
    gap: GapFinding
    action: str
    estimated_effort_hours: float
    files_to_modify: tuple[str, ...] = ()
    files_to_create: tuple[str, ...] = ()
    dependencies: tuple[str, ...] = ()

    def to_dict(self) -> dict:
        return {
            "req_id": self.gap.requirement.req_id,
            "action": self.action,
            "effort_hours": self.estimated_effort_hours,
            "files_to_modify": list(self.files_to_modify),
            "files_to_create": list(self.files_to_create),
            "priority": self.gap.requirement.priority.value,
        }


@dataclass(frozen=True)
class GapAnalysisReport:
    spec_name: str
    findings: tuple[GapFinding, ...]
    remediation_plan: tuple[RemediationStep, ...] = ()
    generated_at: str = ""
    codebase_path: str = ""

    @property
    def total_requirements(self) -> int:
        return len(self.findings)

    @property
    def implemented_count(self) -> int:
        return sum(1 for f in self.findings if f.status == RequirementStatus.IMPLEMENTED)

    @property
    def gap_count(self) -> int:
        return sum(1 for f in self.findings if f.is_gap)

    @property
    def gap_rate(self) -> float:
        return (self.gap_count / self.total_requirements * 100) if self.total_requirements else 0.0

    @property
    def missing_count(self) -> int:
        return sum(1 for f in self.findings if f.status == RequirementStatus.MISSING)

    @property
    def partial_count(self) -> int:
        return sum(1 for f in self.findings if f.status == RequirementStatus.PARTIAL)

    @property
    def total_remediation_hours(self) -> float:
        return sum(s.estimated_effort_hours for s in self.remediation_plan)

    def to_dict(self) -> dict:
        return {
            "spec_name": self.spec_name,
            "generated_at": self.generated_at,
            "summary": {
                "total": self.total_requirements,
                "implemented": self.implemented_count,
                "gaps": self.gap_count,
                "gap_rate": round(self.gap_rate, 1),
                "missing": self.missing_count,
                "partial": self.partial_count,
                "remediation_hours": round(self.total_remediation_hours, 1),
            },
            "findings": [f.to_dict() for f in self.findings],
            "remediation": [s.to_dict() for s in self.remediation_plan],
        }


def parse_spec_requirements(content: str, spec_name: str = "spec") -> list[Requirement]:
    """Parse requirements from a markdown specification document."""
    requirements = []
    current_section = ""
    req_counter = 0

    heading_re = re.compile(r"^(#{1,4})\s+(.+)$")
    req_re = re.compile(r"^[-*]\s+(?:\*\*)?(.+?)(?:\*\*)?:\s*(.+)$")
    numbered_re = re.compile(r"^(\d+\.(?:\d+\.?)*)\s+(.+)$")

    for line in content.splitlines():
        line = line.strip()
        heading = heading_re.match(line)
        if heading:
            current_section = heading.group(2).strip()
            continue

        req_match = req_re.match(line)
        numbered_match = numbered_re.match(line)

        if req_match:
            req_counter += 1
            title = req_match.group(1).strip()
            desc = req_match.group(2).strip()
            keywords = _extract_keywords(title + " " + desc)
            requirements.append(Requirement(
                req_id=f"{spec_name}-{req_counter:03d}",
                title=title,
                description=desc,
                keywords=keywords,
                section=current_section,
                priority=_infer_priority(title, desc),
                req_type=_infer_type(title, desc),
            ))
        elif numbered_match:
            req_counter += 1
            req_id_str = numbered_match.group(1).rstrip(".")
            text = numbered_match.group(2).strip()
            keywords = _extract_keywords(text)
            requirements.append(Requirement(
                req_id=req_id_str,
                title=text[:80],
                description=text,
                keywords=keywords,
                section=current_section,
                priority=_infer_priority(text, ""),
                req_type=_infer_type(text, ""),
            ))

    return requirements


def _extract_keywords(text: str) -> tuple[str, ...]:
    words = re.findall(r"[A-Z][a-z]+|[a-z]{4,}", text)
    stopwords = {"this", "that", "with", "from", "have", "should", "must", "when", "they", "their", "into", "also"}
    return tuple(set(w.lower() for w in words if w.lower() not in stopwords))


def _infer_priority(title: str, desc: str) -> Priority:
    text = (title + " " + desc).lower()
    if any(w in text for w in ("critical", "security", "auth", "must")):
        return Priority.CRITICAL
    if any(w in text for w in ("important", "required", "shall")):
        return Priority.HIGH
    if any(w in text for w in ("optional", "nice", "should")):
        return Priority.LOW
    return Priority.MEDIUM


def _infer_type(title: str, desc: str) -> RequirementType:
    text = (title + " " + desc).lower()
    if any(w in text for w in ("api", "endpoint", "rest", "graphql")):
        return RequirementType.API
    if any(w in text for w in ("ui", "page", "screen", "button", "form", "display")):
        return RequirementType.UI
    if any(w in text for w in ("database", "schema", "model", "migration")):
        return RequirementType.DATA
    if any(w in text for w in ("auth", "permission", "role", "security", "encrypt")):
        return RequirementType.SECURITY
    if any(w in text for w in ("performance", "cache", "latency", "throughput")):
        return RequirementType.PERFORMANCE
    return RequirementType.FUNCTIONAL


def scan_codebase(root_dir: str | Path, extensions: tuple[str, ...] = (".py", ".ts", ".js", ".tsx", ".jsx")) -> dict[str, str]:
    """Scan a codebase directory and return file contents indexed by path."""
    root = Path(root_dir)
    files: dict[str, str] = {}
    for ext in extensions:
        for filepath in root.rglob(f"*{ext}"):
            if any(part.startswith(".") or part == "node_modules" for part in filepath.parts):
                continue
            try:
                files[str(filepath.relative_to(root))] = filepath.read_text(encoding="utf-8", errors="replace")
            except (OSError, UnicodeDecodeError):
                continue
    return files


def analyze_gaps(
    requirements: list[Requirement],
    codebase_files: dict[str, str],
) -> list[GapFinding]:
    """Compare requirements against codebase to find gaps."""
    findings = []
    for req in requirements:
        evidence_list: list[ImplementationEvidence] = []
        for file_path, content in codebase_files.items():
            lines = content.splitlines()
            for keyword in req.keywords:
                for line_num, line in enumerate(lines, 1):
                    if keyword.lower() in line.lower():
                        confidence = _compute_confidence(keyword, line, req)
                        evidence_list.append(ImplementationEvidence(
                            file_path=file_path,
                            line_number=line_num,
                            matched_keyword=keyword,
                            snippet=line.strip()[:120],
                            confidence=confidence,
                        ))

        unique_evidence = _deduplicate_evidence(evidence_list)
        coverage = _compute_coverage(req, unique_evidence)
        status = _determine_status(coverage, unique_evidence)

        findings.append(GapFinding(
            requirement=req,
            status=status,
            evidence=tuple(unique_evidence),
            coverage_score=coverage,
        ))
    return findings


def _compute_confidence(keyword: str, line: str, req: Requirement) -> float:
    score = 0.3
    if keyword.lower() in line.lower().split():
        score += 0.2
    other_kw = [k for k in req.keywords if k != keyword]
    matched_others = sum(1 for k in other_kw if k.lower() in line.lower())
    if other_kw:
        score += 0.3 * (matched_others / len(other_kw))
    return min(score, 1.0)


def _deduplicate_evidence(evidence: list[ImplementationEvidence]) -> list[ImplementationEvidence]:
    seen: set[str] = set()
    result = []
    for e in evidence:
        key = f"{e.file_path}:{e.line_number}:{e.matched_keyword}"
        if key not in seen:
            seen.add(key)
            result.append(e)
    return sorted(result, key=lambda e: -e.confidence)[:10]


def _compute_coverage(req: Requirement, evidence: list[ImplementationEvidence]) -> float:
    if not evidence:
        return 0.0
    if not req.keywords:
        return 0.0
    matched_keywords = set(e.matched_keyword for e in evidence)
    keyword_coverage = len(matched_keywords) / len(req.keywords)
    avg_confidence = sum(e.confidence for e in evidence) / len(evidence)
    return min((keyword_coverage * 0.6 + avg_confidence * 0.4), 1.0)


def _determine_status(coverage: float, evidence: list[ImplementationEvidence]) -> RequirementStatus:
    if not evidence:
        return RequirementStatus.MISSING
    if coverage >= 0.7:
        return RequirementStatus.IMPLEMENTED
    if coverage >= 0.3:
        return RequirementStatus.PARTIAL
    return RequirementStatus.MISSING


def generate_remediation_plan(findings: list[GapFinding]) -> list[RemediationStep]:
    """Generate a prioritized remediation plan for all gaps."""
    gaps = [f for f in findings if f.is_gap]
    priority_order = {Priority.CRITICAL: 0, Priority.HIGH: 1, Priority.MEDIUM: 2, Priority.LOW: 3}
    gaps.sort(key=lambda g: priority_order.get(g.requirement.priority, 99))

    steps = []
    for gap in gaps:
        effort = {"missing": 4.0, "partial": 2.0, "incorrect": 3.0}.get(gap.status.value, 2.0)
        if gap.requirement.priority == Priority.CRITICAL:
            effort *= 0.8  # higher priority, push faster

        action = {
            RequirementStatus.MISSING: f"Implement {gap.requirement.title} from scratch",
            RequirementStatus.PARTIAL: f"Complete implementation of {gap.requirement.title}",
            RequirementStatus.INCORRECT: f"Fix incorrect implementation of {gap.requirement.title}",
        }.get(gap.status, f"Review {gap.requirement.title}")

        existing_files = tuple(set(e.file_path for e in gap.evidence))
        steps.append(RemediationStep(
            gap=gap,
            action=action,
            estimated_effort_hours=effort,
            files_to_modify=existing_files if gap.status != RequirementStatus.MISSING else (),
        ))
    return steps


def run_analysis(
    spec_content: str,
    codebase_path: str | Path,
    spec_name: str = "spec",
) -> GapAnalysisReport:
    """Run a complete gap analysis: parse spec, scan code, analyze, remediate."""
    requirements = parse_spec_requirements(spec_content, spec_name)
    codebase_files = scan_codebase(codebase_path)
    findings = analyze_gaps(requirements, codebase_files)
    remediation = generate_remediation_plan(findings)

    return GapAnalysisReport(
        spec_name=spec_name,
        findings=tuple(findings),
        remediation_plan=tuple(remediation),
        generated_at=datetime.now(timezone.utc).isoformat(),
        codebase_path=str(codebase_path),
    )


def format_report(report: GapAnalysisReport) -> str:
    """Format gap analysis report as human-readable text."""
    lines = []
    lines.append("=" * 60)
    lines.append(f"  GAP ANALYSIS REPORT — {report.spec_name}")
    lines.append(f"  Generated: {report.generated_at}")
    lines.append("=" * 60)
    lines.append(f"  Requirements: {report.total_requirements}")
    lines.append(f"  Implemented:  {report.implemented_count}")
    lines.append(f"  Gaps:         {report.gap_count} ({report.gap_rate:.1f}%)")
    lines.append(f"  Missing:      {report.missing_count}")
    lines.append(f"  Partial:      {report.partial_count}")
    lines.append("")

    if report.gap_count:
        lines.append("  GAPS FOUND:")
        lines.append("-" * 60)
        for f in report.findings:
            if f.is_gap:
                icon = {"missing": "X", "partial": "~", "incorrect": "!"}[f.status.value]
                lines.append(f"  [{icon}] {f.requirement.req_id}: {f.requirement.title}")
                lines.append(f"      Priority: {f.requirement.priority.value} | Coverage: {f.coverage_score:.0%}")
        lines.append("")

    if report.remediation_plan:
        lines.append("  REMEDIATION PLAN:")
        lines.append("-" * 60)
        for i, step in enumerate(report.remediation_plan, 1):
            lines.append(f"  {i}. [{step.gap.requirement.priority.value.upper()}] {step.action}")
            lines.append(f"     Effort: {step.estimated_effort_hours:.1f}h")
        lines.append(f"\n  Total estimated effort: {report.total_remediation_hours:.1f}h")

    lines.append("=" * 60)
    return "\n".join(lines)
