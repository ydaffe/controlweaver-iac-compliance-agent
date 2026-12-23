# 1. Find problems with rules, not a model

**Decision.** Detection is plain Python. A model only maps findings to controls and drafts fixes.

**Why.** An auditor needs the same input to give the same findings, and a rule can be tested. A
model would also have to read every file, which costs more and sends more private code out.

**Cost.** The scanner only knows the 40 problems someone wrote a rule for.
