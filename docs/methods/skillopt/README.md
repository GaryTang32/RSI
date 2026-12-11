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

There is no claims audit yet. One live check with Claude Haiku on example 01's house-rule tickets (held-out 0.846 ->
0.962, +0.115 [+0.013, +0.231], one run, $2.02) is in [implementation.md](implementation.md#live-check-10-dec-2026);
the script is `experiments/skillopt/live_house_rules.py`. A second run with a 33-ticket selection split reached
1.000 on the same held-out tickets (+0.154 [+0.051, +0.269], $1.73). Against GEPA over three seeds each, both
averaged 0.991 on the held-out tickets: no difference on this task, which is too easy to separate them
(`experiments/skillopt/compare_gepa.py`).
