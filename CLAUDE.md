# Rules
- Any UX/UI changes verify in claude in chrome or with playwright mcp
- Think of this project as a swissarmy knife of agent builds. Do not couple stuff together too much, as we will adapt the codebase for different clients based on their own internal structure. Develop features that can work on their own and can be combined like LEGOs. If you have concerns about tight coupling raise them
- Think deeply when deciding how and which tests to write, do not overspam me with tests. Make them actually useful. Keep the overall structure of tests make sense and keep them tidy.
- if you are using git worktrees when building stuff delete worktree after pr merge
- before making PR always run relevant tests
