# Status

- 2026-12-18 Graded 5/10. One plan: plan.md. Gate decided by the agent (gates handed over 2026-12-14).
- 2026-12-18 Tracer round: a throwaway Claude conversation was resumed by id with a new prompt and remembered its first message, from its own folder and from another. 75 of 75 Hotiron pages that name a conversation have its transcript on disk.
- Slices: 1 wake.py · 2 reopen in hand() · 3 the button
- 2026-12-18 Second opinion (Codex, one round): counted-as-sent too early, a launch Terminal Delight asks about, double wakes, and the conversation's tie to the page. All four addressed; the fifth (earlier notes dropped) was already handled.
- 2026-12-18 Built: all three slices. test_wake 15 OK, test_doors 17 OK, test_agent's new Woken test OK (one older failure, issue 12), test_window 56 with only the four settings book failures of issue 11.
- 2026-12-18 Released into hotiron and main. The grade held at 5: one plan was enough, and the second opinion changed the build, not the shape.
- 2026-12-21 An outside review of this send found ten faults in what happens after the tab opens: notes counted as delivered with no receipt, queued for good, stranded, or given to two agents (issues 15 to 19). All were real and are fixed, with issue 20. The rule since: a send ends delivered only on a receipt, and otherwise is kept, with every earlier answer it took along.
