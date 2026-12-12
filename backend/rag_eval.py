"""RAG evaluation using Ragas/DeepEval when configured, with lexical fallback."""

import os
import re
from models import Finding, RagSample

PASS_THRESHOLD = 0.7


def _tokens(text: str) -> set[str]:
    """Extract lowercase alphanumeric tokens."""
    return set(re.findall(r"[a-z0-9]+", text.lower()))


def _lexical_scores(samples: list[RagSample]) -> dict[str, float]:
    """Compute deterministic faithfulness, answer_relevance, and context_precision."""
    faith_list: list[float] = []
    rel_list: list[float] = []
    prec_list: list[float] = []
    for s in samples:
        ans = _tokens(s.answer)
        ctx = _tokens(" ".join(s.contexts))
        exp = _tokens(s.expected_answer)
        faith_list.append(len(ans & ctx) / max(len(ans), 1) if ans else 0.0)
        rel_list.append(len(ans & exp) / max(len(ans | exp), 1) if (ans or exp) else 0.0)
        hits = sum(1 for c in s.contexts if _tokens(c) & exp)
        prec_list.append(hits / max(len(s.contexts), 1))
    n = len(samples)
    return {
        "faithfulness": round(sum(faith_list) / n, 3),
        "answer_relevance": round(sum(rel_list) / n, 3),
        "context_precision": round(sum(prec_list) / n, 3),
    }


def _try_ragas_deepeval(samples: list[RagSample]) -> tuple[dict[str, float], str] | None:
    """Run Ragas evaluation when installed and an evaluator API key is present."""
    if not (os.getenv("OPENAI_API_KEY") or os.getenv("GEMINI_API_KEY")):
        return None
    try:
        from datasets import Dataset
        from ragas import evaluate
        from ragas.metrics import answer_relevancy, context_precision, faithfulness

        ds = Dataset.from_dict({
            "question": [s.question for s in samples],
            "answer": [s.answer for s in samples],
            "contexts": [s.contexts for s in samples],
            "ground_truth": [s.expected_answer for s in samples],
        })
        res = evaluate(ds, metrics=[faithfulness, answer_relevancy, context_precision])
        scores = {
            "faithfulness": round(float(res["faithfulness"]), 3),
            "answer_relevance": round(float(res["answer_relevancy"]), 3),
            "context_precision": round(float(res["context_precision"]), 3),
        }
        return scores, "ragas"
    except Exception:
        return None


def evaluate_rag_samples(samples: list[RagSample]) -> list[Finding]:
    """Evaluate RAG samples and return metric findings for the scan report."""
    ragas_out = _try_ragas_deepeval(samples)
    scores, engine = ragas_out if ragas_out else (_lexical_scores(samples), "lexical-fallback")
    findings: list[Finding] = []
    for metric, val in scores.items():
        passed = val >= PASS_THRESHOLD
        findings.append(Finding(
            check=f"rag:{metric}",
            category="ai_quality",
            status="Done" if passed else "Missing",
            severity="info" if passed else "medium",
            evidence=f"score={val:.3f} (engine={engine})",
            fix="None" if passed else f"Improve {metric} above {PASS_THRESHOLD} in retrieval/prompting.",
        ))
    return findings
