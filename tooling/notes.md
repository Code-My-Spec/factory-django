# Why each piece exists

- `keep_out` on the builder: the rule "never change the acceptance tests" used to live only in a prompt. Now a check fails the step and names the file.
- `keep_out` on the tester: the tester writes tests, not the app. If a test needs app code, that is the builder's job.
- `settings: project`: Spec Kit installs its skills into the app's own `.claude/` folder, so the workers must load project settings to see them.
- No skills or MCP servers yet. Three features went through without a mistake that a skill would have stopped.
