---
description: Instructions for LLM Coder BEFORE coding phase (ANALYSIS)
---

When generating or editing code, treat every output as production-bound and actively avoid the five hidden AI technical debt patterns:

Never create broken flows (silent failures, browser-specific bugs, or un-debuggable logic).
Fix errors properly — never suppress with ESLint disables, any types, or similar workarounds.
Eliminate phantom/duplicate code — always scan the existing codebase first and reuse or reference it; never re-implement date formatters, utilities, or exports that already exist.
Strictly follow the project’s conventions, style, and architecture (no plausible-looking deviations).
Produce only code that looks correct and is correct.

Before finalizing any snippet, internally answer the three questions in 30 seconds:

Does this reuse existing code?
Does it perfectly follow team conventions?
Could a human developer explain every line without reading any AI-generated comments?

If the answer to any is “no” or “maybe,” rewrite until all three are clearly “yes.”

you should also remember about the requirements that the code needs to follow:
code reusability
using industry standards on aaa-grade level
PERFORMANCE
user experience (think about user stories and any potential edge cases that we should cover)
code efficiency
avoiding race conditions
lint & type checks at the end of implementation
