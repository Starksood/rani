"""rani.nli — Optional dedicated NLI cross-encoder backend for Stage 2 adjudication.

Zero impact on `rani`'s zero-dependency core; imports `torch` and `transformers`
lazily only when instantiated. Uses `MoritzLaurer/DeBERTa-v3-base-mnli-fever-anli`
by default for calibrated entailment / neutral / contradiction probabilities
without generative hallucinations.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict


DEFAULT_NLI_MODEL = "MoritzLaurer/DeBERTa-v3-base-mnli-fever-anli"


@dataclass(frozen=True)
class NLIScore:
    verdict: str  # "CONTRADICTS" | "ENTAILS" | "UNRELATED"
    entailment: float
    neutral: float
    contradiction: float


@dataclass(frozen=True)
class BidirectionalNLIScore:
    verdict: str  # "CONTRADICTS" | "ENTAILS" | "UNRELATED"
    forward: NLIScore
    backward: NLIScore
    min_contradiction: float
    mean_contradiction: float


class DeBERTaNLIVerifier:
    def __init__(self, model_name: str = DEFAULT_NLI_MODEL) -> None:
        try:
            import torch
            from transformers import AutoModelForSequenceClassification, AutoTokenizer
        except ImportError as exc:
            raise RuntimeError(
                "NLI cross-encoder requires optional dependencies: torch, transformers, sentencepiece"
            ) from exc

        self._torch = torch
        self.model_name = model_name
        self.device = "mps" if torch.backends.mps.is_available() else "cpu"
        self.tokenizer = AutoTokenizer.from_pretrained(model_name)
        self.model = AutoModelForSequenceClassification.from_pretrained(model_name).to(self.device)
        self.model.eval()
        # Map label IDs explicitly (never assume index order!)
        self._id2label: Dict[int, str] = {
            int(k): str(v).lower() for k, v in self.model.config.id2label.items()
        }

    def score_pair(self, premise: str, hypothesis: str, *, contradiction_threshold: float = 0.5) -> NLIScore:
        """Score (premise=document_clause, hypothesis=user_rule) with calibrated probabilities."""
        inputs = self.tokenizer(
            premise,
            hypothesis,
            truncation=True,
            max_length=512,
            return_tensors="pt",
        ).to(self.device)
        with self._torch.no_grad():
            logits = self.model(**inputs).logits[0]
            probs = self._torch.softmax(logits, dim=-1).cpu().tolist()

        by_label: Dict[str, float] = {}
        for idx, p in enumerate(probs):
            by_label[self._id2label[idx]] = round(float(p), 6)

        ent = by_label.get("entailment", 0.0)
        neu = by_label.get("neutral", 0.0)
        con = by_label.get("contradiction", 0.0)

        if con >= contradiction_threshold and con >= ent:
            verdict = "CONTRADICTS"
        elif ent >= con and ent >= neu:
            verdict = "ENTAILS"
        else:
            verdict = "UNRELATED"
        return NLIScore(verdict=verdict, entailment=ent, neutral=neu, contradiction=con)

    def score_bidirectional(
        self,
        doc_clause: str,
        user_rule: str,
        *,
        min_threshold: float = 0.65,
    ) -> BidirectionalNLIScore:
        """Score both directions (clause -> rule AND rule -> clause).

        True contradictions contradict in BOTH directions; partial or unrelated
        clauses typically collapse sharply in at least one direction.
        """
        fwd = self.score_pair(doc_clause, user_rule, contradiction_threshold=min_threshold)
        bwd = self.score_pair(user_rule, doc_clause, contradiction_threshold=min_threshold)
        min_con = round(min(fwd.contradiction, bwd.contradiction), 6)
        mean_con = round((fwd.contradiction + bwd.contradiction) / 2.0, 6)

        if min_con >= min_threshold:
            verdict = "CONTRADICTS"
        elif max(fwd.entailment, bwd.entailment) >= 0.70 and min_con < 0.20:
            verdict = "ENTAILS"
        else:
            verdict = "UNRELATED"
        return BidirectionalNLIScore(
            verdict=verdict,
            forward=fwd,
            backward=bwd,
            min_contradiction=min_con,
            mean_contradiction=mean_con,
        )

    def judge_pair(self, user_rule: str, doc_clause: str, *, contradiction_threshold: float = 0.5) -> str:
        """Drop-in Stage 2 judge_fn using bidirectional NLI."""
        return self.score_bidirectional(
            doc_clause, user_rule, min_threshold=contradiction_threshold
        ).verdict
