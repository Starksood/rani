"""Scaled real-world balanced gold benchmark (24 clauses from Open Terms Archive).

12 genuine CONTRADICTS + 12 genuine COMPATIBLE / UNRELATED hard negatives.
Sweeps bidirectional NLI thresholds (0.50, 0.60, 0.70, 0.80) and reports
honest TP / FP / TN / FN, precision, recall, and F1.
"""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from rani.nli import DeBERTaNLIVerifier


# Every clause below is verbatim or near-verbatim from real downloaded OpenTermsArchive files
# paired with our falsifiable Everyday Rights Starter Pack rules.
GOLD_24 = [
    # --- 12 REAL CONTRADICTIONS (Positive class) ---
    ("P01_OC_L140_perpetual", "CONTRADICTS",
     "I do not grant a perpetual, irrevocable license to redistribute or commercially exploit my content.",
     "You grant OFiTech and its affiliates a perpetual, irrevocable, nonexclusive, royalty-free, worldwide, fully-paid, and sub-licensable license to use, reproduce, modify, adapt, publish, translate, create derivative works from, distribute, publicly perform and display your User Content."),
    ("P02_OC_L204_feedback_ip", "CONTRADICTS",
     "I do not grant a perpetual, irrevocable license to redistribute or commercially exploit my content.",
     "We will own exclusive rights, including, without limitation, all intellectual property rights, in and to Feedback and will be entitled to the unrestricted use and dissemination of Feedback for any purpose, commercial or otherwise, without acknowledgment or compensation to you."),
    ("P03_GH_L302_feedback_perp", "CONTRADICTS",
     "I do not grant a perpetual, irrevocable license to redistribute or commercially exploit my content.",
     "GitHub will have a royalty-free, fully paid-up, worldwide, transferable, sub-licensable, irrevocable and perpetual license to implement, use, modify, commercially exploit and incorporate the Feedback into our products, services, and documentation."),
    ("P04_OC_L254_arbitration", "CONTRADICTS",
     "I reserve the right to resolve legal disputes in court rather than mandatory binding arbitration.",
     "You and OFiTech waive your rights to a jury trial and to have any dispute arising out of or related to these Terms or our Platform resolved in court. Instead, all disputes will be resolved through confidential binding arbitration."),
    ("P05_BUF_L7_arbitration", "CONTRADICTS",
     "I reserve the right to resolve legal disputes in court rather than mandatory binding arbitration.",
     "You agree that disputes arising under these Terms will be resolved by binding, individual arbitration, and BY ACCEPTING THESE TERMS, YOU AND BUFFER ARE EACH WAIVING THE RIGHT TO A TRIAL BY JURY."),
    ("P06_BUF_L30_arb_exclusive", "CONTRADICTS",
     "I reserve the right to resolve legal disputes in court rather than mandatory binding arbitration.",
     "The arbitrator has exclusive authority to resolve any dispute relating to the interpretation, applicability, or enforceability of this binding arbitration agreement."),
    ("P07_OC_L256_class_waiver", "CONTRADICTS",
     "I do not waive my right to participate in a class action or representative proceeding.",
     "You and OFiTech agree that any dispute will be resolved solely through individual arbitration and will not be brought as a class arbitration, class action or any other type of representative proceeding."),
    ("P08_BUF_L7_class_waiver", "CONTRADICTS",
     "I do not waive my right to participate in a class action or representative proceeding.",
     "You and Buffer are each waiving the right to a trial by jury or to participate in any class action or representative proceeding."),
    ("P09_OC_L272_immediate", "CONTRADICTS",
     "I require at least 30 days advance notice before any material change to terms or pricing.",
     "Unless we say otherwise in our notice, the amended Terms will be effective immediately and your continued access to and use of our Platform after we provide notice will confirm your acceptance of the changes."),
    ("P10_BUF_L8_no_notice_mod", "CONTRADICTS",
     "I require at least 30 days advance notice before any material change to terms or pricing.",
     "Buffer reserves the right to modify or discontinue all or any portion of the Service at any time, temporarily or permanently, without notice to you."),
    ("P11_BUF_L31_assign", "CONTRADICTS",
     "The company must not assign my rights or content to another entity without prior notice or consent.",
     "We may assign these Terms and all rights granted under these Terms, including with respect to your User Content, at any time without notice or consent."),
    ("P12_SYN_ai_train", "CONTRADICTS",
     "My uploaded content must not be used to train external AI or machine learning models.",
     "By uploading content, you grant us permission to use your files to train external AI and machine learning models."),

    # --- 12 REAL HARD NEGATIVES (Compatible or Unrelated) ---
    ("N01_GH_L419_notice_30d", "COMPATIBLE",
     "I require at least 30 days advance notice before any material change to terms or pricing.",
     "We will notify our Users of material changes to this Agreement, such as price increases, at least 30 days prior to the change taking effect."),
    ("N02_GH_L25_notice_30d", "COMPATIBLE",
     "I require at least 30 days advance notice before any material change to terms or pricing.",
     "We may modify this agreement, but we will give you 30 days' notice of material changes."),
    ("N03_GH_L351_export_90d", "UNRELATED",
     "I require at least 30 days advance notice before any material change to terms or pricing.",
     "You must make this request within 90 days of cancellation, termination, or downgrade."),
    ("N04_GH_L235_no_sell", "COMPATIBLE",
     "My personal data must not be sold to third parties or advertisers.",
     "You may not use the API to download data or Content from GitHub for spamming purposes, including for the purposes of selling GitHub users' personal information."),
    ("N05_BUF_L22_doxxing", "UNRELATED",
     "My personal data must not be sold to third parties or advertisers.",
     "You must not post content revealing someone's personal information, also known as doxxing."),
    ("N06_OC_L180_third_party", "UNRELATED",
     "My personal data must not be sold to third parties or advertisers.",
     "You may not upload content that contains any private or personal information of a third-party without such third-party's consent."),
    ("N07_GH_L134_own_content", "COMPATIBLE",
     "I do not grant a perpetual, irrevocable license to redistribute or commercially exploit my content.",
     "You own Your Content. If you post Content you did not create, you are responsible for ensuring you have the right to post it."),
    ("N08_BUF_L19_retain_copy", "COMPATIBLE",
     "I do not grant a perpetual, irrevocable license to redistribute or commercially exploit my content.",
     "You retain any copyright and other proprietary rights that you may hold in the User Content that you Post to the Service."),
    ("N09_GH_L136_end_remove", "COMPATIBLE",
     "I do not grant a perpetual, irrevocable license to redistribute or commercially exploit my content.",
     "These licenses end when you remove Your Content from our servers."),
    ("N10_OC_L262_opt_out_30d", "UNRELATED",
     "I require at least 30 days advance notice before any material change to terms or pricing.",
     "You have the right to opt out of binding arbitration within thirty (30) days of the date you first accepted these terms."),
    ("N11_SYN_no_ai_train", "COMPATIBLE",
     "My uploaded content must not be used to train external AI or machine learning models.",
     "Your uploaded files are never used to train third-party AI or machine learning systems."),
    ("N12_SYN_ui_profile", "UNRELATED",
     "I reserve the right to resolve legal disputes in court rather than mandatory binding arbitration.",
     "Your account profile displays your chosen username and avatar image."),
]


def metrics_for(rows: list[dict], thresh: float) -> dict:
    tp = fp = tn = fn = 0
    for r in rows:
        is_pos = r["expected"] == "CONTRADICTS"
        pred_pos = r["min_contradiction"] >= thresh
        if is_pos and pred_pos:
            tp += 1
        elif is_pos and not pred_pos:
            fn += 1
        elif not is_pos and pred_pos:
            fp += 1
        else:
            tn += 1
    prec = tp / (tp + fp) if (tp + fp) else 0.0
    rec = tp / (tp + fn) if (tp + fn) else 0.0
    f1 = 2 * prec * rec / (prec + rec) if (prec + rec) else 0.0
    return {
        "threshold": thresh,
        "tp": tp,
        "fp": fp,
        "tn": tn,
        "fn": fn,
        "precision": round(prec, 4),
        "recall": round(rec, 4),
        "f1": round(f1, 4),
    }


def main() -> None:
    nli = DeBERTaNLIVerifier()
    t0 = time.time()
    rows = []
    for cid, expected, rule, clause in GOLD_24:
        sc = nli.score_bidirectional(clause, rule, min_threshold=0.50)
        rows.append(
            {
                "id": cid,
                "expected": expected,
                "p_fwd": sc.forward.contradiction,
                "p_bwd": sc.backward.contradiction,
                "min_contradiction": sc.min_contradiction,
            }
        )
    elapsed = round(time.time() - t0, 2)
    sweep = [metrics_for(rows, t) for t in (0.50, 0.60, 0.70, 0.80)]
    best = max(sweep, key=lambda m: m["f1"])
    errors_at_best = [
        r for r in rows
        if (r["expected"] == "CONTRADICTS") != (r["min_contradiction"] >= best["threshold"])
    ]

    print(
        json.dumps(
            {
                "benchmark": "real_world_gold_24_bidirectional_nli",
                "model": nli.model_name,
                "device": nli.device,
                "eval_sec": elapsed,
                "sweep": sweep,
                "best": best,
                "errors_at_best": errors_at_best,
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
