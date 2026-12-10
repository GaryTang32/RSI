# SkillOpt

Trainable skill documents for frozen agents (Yang et al., arXiv 2605.23904; code `microsoft/SkillOpt`, MIT): an
optimizer model turns scored rollouts into bounded edits to one Markdown skill, a cosine-decayed "textual learning
rate" caps how many edits a step may keep, and an edit survives only if the skill then scores strictly higher on a
selection split. The output is one portable `best_skill.md`.

1. [paper-spec.md](paper-spec.md): what the paper and its reference code specify, with sources and the places they
   disagree.
2. [implementation.md](implementation.md): module map, API, deviations, tests and limitations of `rsi/skillopt`.
3. Skill reference: `.claude/skills/rsi-improve/methods/skillopt.md`; its statements about this package are
   quote-checked in `docs/skill-claims/ledger/skillopt.jsonl`.

There is no claims audit or live experiment yet: the method was added on 10 Dec 2026 and is checked offline only.
