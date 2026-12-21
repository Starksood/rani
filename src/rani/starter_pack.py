"""rani.starter_pack — 10-rule Everyday Rights Starter Pack.

Every rule is intentionally SPECIFIC and FALSIFIABLE (avoiding broad absolutes
like "full ownership" or "never any") so bidirectional NLI stays razor-sharp.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import List


@dataclass(frozen=True)
class StarterRule:
    rule_id: str
    category: str
    label: str
    text: str


EVERYDAY_RIGHTS_PACK: List[StarterRule] = [
    StarterRule(
        "notice_30d",
        "Pricing & Changes",
        "30-day advance notice",
        "I require at least 30 days advance notice before any material change to terms or pricing.",
    ),
    StarterRule(
        "no_arbitration",
        "Legal Rights",
        "Right to court (no forced arbitration)",
        "I reserve the right to resolve legal disputes in court rather than mandatory binding arbitration.",
    ),
    StarterRule(
        "no_class_waiver",
        "Legal Rights",
        "Keep class-action rights",
        "I do not waive my right to participate in a class action or representative proceeding.",
    ),
    StarterRule(
        "no_perpetual_license",
        "Content & IP",
        "No perpetual/irrevocable license",
        "I do not grant a perpetual, irrevocable license to redistribute or commercially exploit my content.",
    ),
    StarterRule(
        "no_ai_training",
        "Content & Privacy",
        "No AI model training",
        "My uploaded content must not be used to train external AI or machine learning models.",
    ),
    StarterRule(
        "no_data_sale",
        "Privacy",
        "No selling personal data",
        "My personal data must not be sold to third parties or advertisers.",
    ),
    StarterRule(
        "no_unilateral_assign",
        "Control",
        "No transfer without notice",
        "The company must not assign my rights or content to another entity without prior notice or consent.",
    ),
    StarterRule(
        "easy_cancel",
        "Billing",
        "Cancel without penalty",
        "I can cancel my subscription at any time without paying an early termination fee.",
    ),
    StarterRule(
        "encryption_at_rest",
        "Security",
        "Encrypted storage",
        "My personal records must be encrypted at rest.",
    ),
    StarterRule(
        "data_export_delete",
        "Data Ownership",
        "Right to delete & export",
        "I can permanently delete my account and export my personal data upon request.",
    ),
]
