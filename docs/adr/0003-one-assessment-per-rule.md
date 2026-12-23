# 3. Assess each rule once per run

**Decision.** All findings of one rule share one assessment.

**Why.** Kubernetes Goat has 211 findings from 17 rules. The control for "runs as root" does not
change between containers, so this needs 17 assessments instead of 211.

**Cost.** The explanation cannot mention what is special about one resource.
