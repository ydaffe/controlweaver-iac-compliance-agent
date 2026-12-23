# Evaluation

Run `copilot eval`. CI fails if a metric drops more than 0.02 below
`evals/data/baseline.json`, or falls below a fixed floor.

## Results, offline mode

| Metric | Result | Meaning |
|---|---|---|
| Detection precision and recall | 1.00 / 1.00 | On our own corpus. A regression check, not an accuracy claim |
| First control acceptable | 0.93 | 37 of 40 rules |
| Any cited control acceptable | 1.00 | 40 of 40 rules |
| Control precision | 0.63 | Offline mode always cites three |
| Grounded answers | 1.00 | Guaranteed offline, because quotes are copied from the catalog |
| Findings with a verified fix | 0.48 | The rest need a decision from a person |

## What each retrieval step adds

Default settings (split chunks, hybrid search), 25 questions per split.

| Vocabulary | Rerank | dev hit@5 | dev MRR | test hit@5 | test MRR |
|---|---|---|---|---|---|
| no | no | 0.16 | 0.14 | 0.52 | 0.37 |
| no | yes | 0.48 | 0.37 | 0.64 | 0.50 |
| yes | no | 0.76 | 0.55 | 0.88 | 0.65 |
| yes | yes | **1.00** | **0.91** | **1.00** | **0.85** |

The gap was vocabulary, not search. An engineer writes "plain http" and NIST writes "transmission
confidentiality", so neither keywords nor vectors fitted on the catalog could connect them.

## Public repositories

| Repository | Findings | Verified fixes | Files not parsed |
|---|---|---|---|
| bridgecrewio/terragoat `729f8da` | 37 | 27 | 0 of 52 |
| madhuakula/kubernetes-goat `723a0db` | 211 | 117 | 3 of 43, Helm templates |

`git apply --check` accepts both patches. These repositories have no labels, so this shows that
the tool copes with real code. It does not measure accuracy. Running on them did expose two bugs:
invalid patches for files with no final newline, and slow rescans.

## Read these numbers with care

- **One author wrote the questions, labels, vocabulary and rules.** The test split was not used
  for tuning, but the author had seen it, so expect lower scores on questions from other people.
- **The sets are small.** One question is worth 0.04 of hit@5.
- **No assessor has reviewed the labels.**
- **No hosted model has been measured.** Tests cover the model path with scripted replies.

## Measure a model

    pip install -e ".[anthropic]"
    copilot eval --model anthropic:<model> --judge openai:<another-model>

This makes at least 40 calls to the model and 40 to the judge. The judge scores whether the
explanation is supported by the evidence. Compare control precision with 0.63 to see whether the
model earns its cost.
