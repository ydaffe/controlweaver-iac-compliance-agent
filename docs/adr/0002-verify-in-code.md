# 2. Verify model output in code

**Decision.** Every citation needs a word-for-word quote from a control that was retrieved in the
same run. Every fix is applied in memory and rescanned. Failures go back to the model at most
twice, and then to a person.

**Why.** Made-up control numbers are the most damaging mistake this tool could make. A string
comparison catches all of them. Asking a second model would catch some.

**Cost.** A grounded citation can still be the wrong control. The mapping eval measures that.
