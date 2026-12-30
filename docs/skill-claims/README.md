# Skill claim ledger

Evidence for every factual claim in `.claude/skills/rsi-improve/` (SKILL.md and `methods/*.md`), checked on 25-26 Oct 2026:
2,410 claims, all matching the skill, 82 of them corrected in the skill during the check (3 on 25 Oct 2026, when the
Dream-RSI docs moved to the paper's v2).

SkillOpt (method 9, added 10 Dec 2026) has 32 `code` rows for what `methods/skillopt.md` says about this package. Its
citations of the SkillOpt paper (arXiv 2605.23904v2) and reference code (`microsoft/SkillOpt`) are not yet backed by
`paper` rows: they come from reading those sources while porting the method, and the reference marks the parts read
only through a summary.

On 28 Dec 2026, 11 rows were added for the regression check and the independent retests of RRSI and Harness²; the
table below includes them. Six more cover the savings report and autoresearch's `paired` rule,
and three (30 Dec 2026) RRSI's `regression_repair`.

| Ledger | Claims | Corrected | Sources |
|---|---|---|---|
| `general` | 48 | 15 | SKILL.md's shared sections vs the `rsi` code and docs |
| `rrsi` | 308 | 6 | arXiv 2609.24972v3 (v1 where it differs); retest, arXiv 2612.22689 |
| `metaharness` | 261 | 12 | arXiv 2603.28052v1 |
| `solpi` | 302 | 9 | arXiv 2609.20519v1 (HTML and PDF text) |
| `gepa` | 288 | 8 | arXiv 2507.19457v2 |
| `autoresearch` | 272 | 8 | karpathy/autoresearch @228791fb; Rehearse, arXiv 2607.27687 |
| `dream` | 303 | 11 | arXiv 2609.14858v2 with Listings 1-2 (v1 where tagged) |
| `evomap` | 415 | 12 | arXiv 2604.15097v4, 2605.25815v4, 2608.23200v4; GEP spec 1.14.0; Evolver README; evomap.ai skill.md and wiki |
| `harness2` | 237 | 5 | arXiv 2610.14224v1; rebuild, arXiv 2612.29132v2; the reference code as quoted in `docs/methods/harness2/paper-spec.md` |
| `skillopt` | 32 | 0 | this package's code (`rsi/skillopt/`); added 10 Dec 2026 |

One JSON object per line in `ledger/<method>.jsonl`:

- `id`, `where` (file and section or SKILL.md line at the time of the check), `claim` (short paraphrase)
- `kind`: `paper` (quote from a source text), `code` / `repo-doc` (quote from this repo), `absent` (the skill says the
  source is silent; `searched` lists the terms that found nothing), `skill-ref` (a SKILL.md line backed by its reference)
- `source`, `quote` (verbatim; `...` joins pieces that occur in order), `verdict` (`match`, or `fixed` when the skill was
  corrected to this claim; `note` then gives the old wording)

## Re-checking

```
python docs/skill-claims/check.py                   # code, repo-doc and skill-ref rows; paper rows skipped
python docs/skill-claims/check.py --corpus DIR      # also paper rows, from DIR/<method>/<file>
```

The paper texts are not committed (third-party text). `sources.json` lists each file's origin, size and sha256;
arXiv HTML was converted with `html2txt.py`, and the checker warns when a corpus file differs from the one used.
A `code` row failing after a code change means the skill may be stale for that claim: update the skill, then the row.
