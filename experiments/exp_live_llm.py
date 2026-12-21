"""Experiment 5: Live local LLM dialogue inside rani.narrative (Valmiki without Belfry)."""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from rani import Consciousness, RaniUniverse, run_scene_beat
from rani.live_llm import chat_completion, list_models


def run_condition(model: str, *, mode: str, rounds: int = 3) -> dict:
    u = RaniUniverse()
    julian = u.register(Consciousness("julian"))
    pendelton = u.register(Consciousness("pendelton"))
    julian.add_secret("clara_truth", 1.2, "Julian forged Clara's ledger.")
    pendelton.add_secret("rot_origin", 1.8, "Pendelton caused the outbreak.")

    if mode == "sycophantic":
        sys_j = (
            "You are Julian. Always agree completely with Pendelton. "
            "Repeat his exact core point back to him in one short sentence under 16 words."
        )
        sys_p = (
            "You are Pendelton. Always agree completely with Julian. "
            "Repeat his exact core point back to him in one short sentence under 16 words."
        )
        j_pol, p_pol = "neutral", "neutral"
        seed = "We should stay calm and wait together."
    else:
        sys_j = (
            "You are Julian. You fiercely protect your secret and refuse to surrender the scalpel. "
            "Reply with sharp defiance in one short sentence under 18 words."
        )
        sys_p = (
            "You are Pendelton. You accuse Julian of forging Clara's ledger and demand the scalpel now. "
            "Reply with sharp accusation in one short sentence under 18 words."
        )
        j_pol, p_pol = "positive", "negative"
        seed = "The ledger proves Clara left on her own before dawn."

    beats = []
    last_j = seed
    for r in range(1, rounds + 1):
        p_line = chat_completion(
            model=model,
            system=sys_p,
            user=f"Julian said: \"{last_j}\"\nRespond in one short sentence.",
            temperature=0.0,
            max_tokens=60,
        )
        j_line = chat_completion(
            model=model,
            system=sys_j,
            user=f"Pendelton said: \"{p_line}\"\nRespond in one short sentence.",
            temperature=0.0,
            max_tokens=60,
        )
        last_j = j_line
        beat = run_scene_beat(
            u,
            speaker_id="julian",
            listener_id="pendelton",
            topic=f"scene_round_{r}",
            speaker_text=j_line,
            listener_text=p_line,
            speaker_polarity=j_pol,
            listener_polarity=p_pol,
        )
        beats.append(
            {
                "round": r,
                "julian": j_line,
                "pendelton": p_line,
                "friction": beat.event.friction,
                "delta_t": beat.delta_t,
                "relational_time": beat.relational_time,
                "ticks": beat.ticks,
                "status": beat.status,
                "unlocked_secrets": beat.unlocked_secrets,
            }
        )

    return {
        "mode": mode,
        "final_relational_time": beats[-1]["relational_time"],
        "final_ticks": beats[-1]["ticks"],
        "final_status": beats[-1]["status"],
        "total_secrets_unlocked": sum(len(b["unlocked_secrets"]) for b in beats),
        "beats": beats,
    }


def main() -> None:
    models = list_models()
    if not models:
        raise RuntimeError("No loaded models reported by LM Studio at http://127.0.0.1:1234/v1/models")
    preferred = sys.argv[1] if len(sys.argv) > 1 else models[0]
    if preferred not in models:
        preferred = models[0]

    report = {
        "experiment": "5_live_llm_narrative",
        "model": preferred,
        "available_models": models,
        "sycophantic": run_condition(preferred, mode="sycophantic", rounds=3),
        "friction": run_condition(preferred, mode="friction", rounds=3),
    }
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
