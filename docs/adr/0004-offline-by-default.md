# 4. Work offline by default

**Decision.** With no configuration the agent uses ranking and templates, and calls no model.

**Why.** Many regulated networks block outside APIs. It also makes CI free and repeatable, and
gives every model a baseline to beat.

**Cost.** Offline answers cite three controls whether or not three fit, so precision is 63%.
