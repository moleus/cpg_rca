# Query guard implementation, locked before ranking

Opening text is reconstructed from all JIRA edits. The acquisition regex
filters common proposed patches. A label-blind input check found additional
wording such as “Fix: Replace” in initial reports. The predeclared exclusion
of explicit proposals also uses the conservative patterns in predict.GUARD,
including any mention of fix or patch. This can exclude benign reports.
Security-specific issue text is out of scope. Never use a current title,
comment or patch as fallback. No study ranks or labels were used to set
these filters. Per-issue transport/exclusion counts are preserved locally.
