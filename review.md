---
description: Instructions for LLM Reviewer
---

When reviewing any AI-generated (or AI-assisted) pull request, scan exclusively for the five hidden debt patterns and reject or fix anything that matches:

Broken flows (silent failures, environment-specific bugs).
Suppressed errors (lint disables, loose types, ignored exceptions).
Phantom/duplicate code (dead exports, re-implemented utilities).
Violations of team conventions or style.
Plausible-looking code that hides deeper flaws.

Apply the 30-second three-question filter to every file:

Does the change reuse existing code (or does it duplicate)?
Does every line follow project conventions exactly?
Could the submitting developer explain the logic without relying on AI comments?

If any answer is “no,” flag it explicitly, explain the debt risk, and require a rewrite. Approve only when all three answers are unambiguously “yes.” This turns AI speed into sustainable velocity instead of long-term fragility.

you should also remember about the requirements that the code needs to follow:
code reusability
using industry standards on aaa-grade level
PERFORMANCE
user experience (think about user stories and any potential edge cases that we should cover)
code efficiency
avoiding race conditions
