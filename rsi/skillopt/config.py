"""SkillOpt hyperparameters, defaulting to the paper (arXiv 2605.23904) and its reference code (microsoft/SkillOpt)."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field


@dataclass
class Config:
    # what is optimised
    skill_file: str | None = None  # None -> domain.skill_path() / component_paths()[0] / "skill.md" / first .md file

    # splits: train (rollouts the optimizer reads), selection (the gate), test (sealed, reporting only)
    train_split: str = "evolve"
    selection_split: str = "val"  # missing -> carved from train_split by selection_frac (warned)
    selection_frac: float = 1 / 3  # reference default split 2:1:7 -> 1/3 of the non-test tasks (paper Table 2a: 4:1:5)
    split_seed: int = 42  # paper and reference: deterministic splits with split_seed=42

    # the loop
    epochs: int = 4
    batch_size: int = 40  # rollout batch per step
    minibatch_size: int = 8  # reflection minibatch
    merge_batch_size: int = 8  # patches merged per merge call (hierarchical until one remains)
    lr_initial: int = 4  # L_0: most edits kept per step ("textual learning rate"; reference learning_rate)
    lr_min: int = 2  # floor of the schedule (reference min_learning_rate)
    lr_schedule: str = "cosine"  # constant | linear | cosine
    failure_below: float | None = None  # a rollout is a failure if score <= this; None -> the bottom of score_range
    step_buffer: bool = True  # epoch-local buffer of previous steps (incl. rejected edits) fed to the analysts
    slow_update: bool = True  # epoch-wise guidance in the protected SLOW_UPDATE region (end of epoch >= 2)
    slow_update_gated: bool = True  # paper Sec. 3.6 gates it; the reference YAML's default is ungated
    slow_update_tasks: int = 20  # train tasks sampled to compare the previous and current epoch's skill
    meta_skill: bool = True  # optimizer-side notes from epoch 2 on; prepended to optimizer prompts, never shipped
    max_skill_chars: int | None = None  # optional cap: a longer candidate is rejected before the gate (none upstream)

    # the gate
    acceptance: str = "strict_improvement"  # strict_improvement (paper) | noise_margin
    noise_margin: float = 0.0  # with acceptance="noise_margin": accept only if S_cand > S_cur + noise_margin
    selection_k: int = 1  # trials per selection task (paper: one; the score is cached by skill hash)

    # budget (any None is ignored)
    max_rollouts: int | None = None  # fresh task rollouts, train + selection
    max_usd: float | None = None  # loop spend across task and optimizer models
    max_wall_s: float | None = None
    max_consecutive_infra_failures: int = 3  # a step whose rollouts all fail as infrastructure errors counts one

    # evaluation
    workers: int = 8
    seed: int = 42  # reference default; epoch batches use random.Random(seed + 1000 * epoch)

    # audit trace (<out_dir>/trace.jsonl, never read by the loop)
    trace: bool = True
    shadow_monitor: bool = True  # score each newly accepted skill on sealed splits, into the trace only
    shadow_splits: list[str] | None = None  # None -> sealed holdout/ood/test present in the suite
    shadow_k: int = 1
    extra: dict = field(default_factory=dict)

    def to_json(self) -> dict:
        return asdict(self)

    @classmethod
    def from_json(cls, d: dict) -> Config:
        return cls(**{k: v for k, v in d.items() if k in cls.__dataclass_fields__})

    def validate(self) -> None:
        if self.epochs < 1 or self.batch_size < 1 or self.minibatch_size < 1:
            raise ValueError("epochs, batch_size and minibatch_size must be >= 1")
        if not 1 <= self.lr_min <= self.lr_initial:
            raise ValueError("need 1 <= lr_min <= lr_initial")
        if self.lr_schedule not in ("constant", "linear", "cosine"):
            raise ValueError("lr_schedule must be 'constant', 'linear' or 'cosine'")
        if self.acceptance not in ("strict_improvement", "noise_margin"):
            raise ValueError("acceptance must be 'strict_improvement' or 'noise_margin'")
        if self.acceptance == "noise_margin" and self.noise_margin < 0:
            raise ValueError("noise_margin must be >= 0")
        if not 0.0 < self.selection_frac < 1.0:
            raise ValueError("selection_frac must be in (0, 1)")
        if self.merge_batch_size < 2:
            raise ValueError("merge_batch_size must be >= 2")
