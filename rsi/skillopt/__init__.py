"""SkillOpt: a trainable skill document for a frozen agent (Yang et al., arXiv 2605.23904; microsoft/SkillOpt)."""

from __future__ import annotations

import warnings
from pathlib import Path

from ..core.artifact import Artifact
from ..core.domain import Domain
from ..core.llm import LLM
from ..core.run import ImprovementResult
from .config import Config
from .edits import OPS, SLOW_BEGIN, SLOW_END, Edit, apply_edit, apply_edits, parse_edits, set_protected, split_protected
from .engine import SkillOptEngine, lr_at, resolve_skill_file
from .mocks import AgentQASkillOptLM, GenericSkillOptLM
from .optimizer import Optimizer


def run(
    domain: Domain,
    seed_artifact: Artifact,
    *,
    llm_task: LLM | None = None,
    llm_propose: LLM | None = None,
    config: Config | None = None,
    out_dir: str | Path | None = None,
) -> ImprovementResult:
    """Optimise one skill file of ``seed_artifact`` on ``domain``; calling again on ``out_dir`` resumes.

    The task model stays frozen; ``llm_propose`` is the optimizer. The returned ``best`` differs from ``baseline``
    only in the skill file, and equals it when no edit beat the selection score."""
    cfg = config or Config()
    if not (cfg.acceptance == "noise_margin" and cfg.noise_margin > 0):
        warnings.warn(
            "SkillOpt: the gate accepts any strict gain on the selection split (the paper's rule), so a no-op edit "
            "can pass by luck; pass acceptance='noise_margin', noise_margin=<delta> to require a real gain",
            stacklevel=2,
        )
    eng = SkillOptEngine(domain, seed_artifact, llm_task=llm_task, llm_propose=llm_propose, config=cfg, out_dir=out_dir)
    eng.run()
    res = eng.result()
    if out_dir:
        res.save(out_dir)
        (Path(out_dir) / "best_skill.md").write_text(res.best[eng.skill_file])
    return res


__all__ = [
    "OPS",
    "SLOW_BEGIN",
    "SLOW_END",
    "AgentQASkillOptLM",
    "Config",
    "Edit",
    "GenericSkillOptLM",
    "Optimizer",
    "SkillOptEngine",
    "apply_edit",
    "apply_edits",
    "lr_at",
    "parse_edits",
    "resolve_skill_file",
    "run",
    "set_protected",
    "split_protected",
]
