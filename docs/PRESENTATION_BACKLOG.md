# Wording and presentation backlog

Owner decision (2026-11-23): decisions about how findings are **worded or displayed** that nothing else in the project depends on are collected here and settled together, after model development is final and before the website goes public. Items that change numbers or methods are not deferred.

| Added | Item | Source | Current state |
|---|---|---|---|
| 2026-11-23 | Emergence wording: "clearly leaves today's range" overstates a 1-SD threshold. Choose final wording and which threshold(s) to headline | Audit 6.3 | Interim: the stricter S/N ≥ 2 numbers are shown beside the S/N ≥ 1 headline |
| 2026-11-23 | README "the width of every range comes mostly from one modelling assumption": true for the gap between the two fire models, not every range | Audit 6.8 | Open |
| 2026-11-23 | Methods page "validated on years it never saw": the projections use the all-years refit; the unseen-year test was of the 1992–2014 fit | Audit 6.8 | Open |
| 2026-11-23 | Public text gives only one direction of error (high-warming increases "probably understated"); `PROJECTIONS.md` also says the upper (constrained) end may be too high | Audit 6.8 | Open |
| 2026-11-23 | "Every stage was audited… rules written before results": website and replays weren't audited, and some choices were made after results (finding 4.6) | Audit 6.8 | Open |
| 2026-11-23 | "Rank correlation 0.39–0.47 in years the model never saw": 2015–2019 were used for tuning | Audit 6.8 | Open |
| 2026-11-23 | California strain note leads with an anecdote (2008, 2020 ignition bursts); the systematic figure (index high on 28 % of the 200 busiest fire days) is more informative | Audit 6.8 | Open |
| 2026-11-23 | Final wording of the Southeast "validated" label | Audit 6.1 | Interim: "validated for Feb–Apr and Oct–Nov; weak in May–Sep" |
| 2026-11-24 | **Website format: analysis report.** Lead with key findings and trends, with figures. Put the explorers (map views, decade animation, emergence, replays, strain calendar) and model outputs further down for readers who want depth. Don't open with every toggle. The owner may share a DS 3100 analysis report as a model | Owner | Deferred to just before publication; build on version B (`site/b/`) as the base, with A's pieces (replay histogram, expected-vs-observed and rank strip, dot-with-range glance, replay speed control) |
| 2026-11-24 | **Reminder for the website design step:** go through the A vs B comparison thoroughly, with the aim of understanding how the design skills changed the interface (`docs/site/COMPARISON.md`, `site/a/NOTES.md`, `site/b/NOTES.md`, private previews of A and B on claude.ai) | Owner | Do this at the start of the website design step |
| 2026-11-24 | Shared fixes for either version: tap/pinch zoom on phones (Southeast cells are 4–5 px wide); neutral colour near ×1 in dark mode; version B's dark mode should also follow the page theme toggle | Agent | With the website design step |
| 2026-11-26 | README "How this was built": "checked every output" overstates the owner's part. Independent AI reviewers and the agents' own audit tables did much of the checking; the owner set the checking process and made the escalation calls | Agent (M12 pass) | Fixed 2026-12-22 (owner asked for this one item before going public) |
