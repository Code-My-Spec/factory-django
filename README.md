# A Django line on Factory

A software factory for one Django app, built on the open-source [Factory](https://github.com/Code-My-Spec/factory) engine with GitHub's [Spec Kit](https://github.com/github/spec-kit) for the spec steps. You order a feature in a sentence. The line writes a spec, waits for your yes, builds it against tests it did not write, shows it to you, and ships what passed.

**Status: five features have been built on it for real. The third went the whole way: pushed, checked by GitHub Actions, merged, deployed with Kamal and health checked.** See "What is tested".

## The line

```mermaid
flowchart LR
  orders[(orders)] --> spec --> specs[(specs)] --> build --> review --> ship --> live[(live)]
  review -- rejected --> build
  ship -- failed --> build
```

The cylinders are stocks, where work waits. The spec line writes specs and gets your yes. An approved spec rests in `specs` until the build line is free, so the next spec can be written and read while a feature is being built. The config runs one of each line. To work on more features at once, raise `count` in `factory.json`.

| Station | Step | Who | How it is checked | A failure goes to |
|---|---|---|---|---|
| spec | kit | script | `specify init` exits 0 | hold |
| spec | specify | agent | you read the spec | |
| spec | approve-spec | you | | specify, with your note |
| build | catch-up | script | the base branch merges into the feature | hold |
| build | plan, tasks | agent | | hold |
| build | tests | a second agent | it may only write under `tests/acceptance` | hold |
| build | implement | agent | the test step | |
| build | test | script | `uv run pytest -q` exits 0 | implement, three times, then hold |
| review | approve | you | | build, with your note |
| ship | ci | script | `gh run watch --exit-status` on the feature branch | build |
| ship | merge | script | git merges it | hold |
| ship | deploy | script | the deploy command exits 0 | build |
| ship | health | script | the health command exits 0 | build |

Anything nobody planned for stops at hold and waits for you.

## Run it

You need the [Factory](https://github.com/Code-My-Spec/factory) harness, cloned beside this repo and built (`cargo build --release --workspace`), `uv`, `claude`, and Spec Kit (`uv tool install specify-cli --from git+https://github.com/github/spec-kit.git@v1.5.1`). Point `config.json` at your app.

```sh
./up
curl -X POST localhost:7885/travelers -d '{"kind": "feature", "key": "delete-note", "station": "orders", "note": "Let me delete a note from the list."}'
curl -s localhost:7885/travelers/delete-note | jq '.traveler | {station, state}'
```

Say yes to the spec, or send it back:

```sh
curl -X POST localhost:7885/travelers/delete-note/evidence -d '{"evidence": [{"name": "approve-spec", "verdict": "done"}]}'
curl -X POST localhost:7885/travelers/delete-note/evidence -d '{"evidence": [{"name": "approve-spec", "verdict": "rejected", "note": "why"}]}'
```

Or order from [beads](https://github.com/gastownhall/beads), the issue tracker, in the app's repo. Run `python3 orders.py` beside `./up`: every ready issue becomes an order, and it is closed when its feature is live.

```sh
cd ../my-app && bd init --skip-agents && bd create "Edit a note" -t feature -d "Let me change the text of a note."
```

The demo is the same with `approve`. Clear a hold with `{"name": "fix", "verdict": "done", "note": "what to do differently"}`.

The work is in `work/<key>`, a git worktree of your app on branch `feature/<key>`.

## config.json

`app` (the app's repo), `base` (its main branch), `test` (the command that must pass), `tests` (the folder only the tester writes), `stack` (told to the agents), `push` (true to push and wait for CI), `deploy` and `health` (one command each, run in the app; left empty, the step is skipped and says so).

## What each worker carries

Each agent's tooling is a folder under `tooling/`, built with the [tooling-builder skill](https://github.com/Code-My-Spec/plugins/tree/main/plugins/foreman/skills/tooling-builder). `guard.json` sets its model, its budget per try, its tools and the files it is kept out of. `equip.py` hands the folder to the agent and checks afterwards.

| Worker | Does | Kept out of |
| --- | --- | --- |
| builder | specify, plan, tasks, implement | the acceptance tests, the deploy config, the CI workflow |
| tester | tests | the app's code and config |

If a worker changes a file it is kept out of, the step fails, names the file, and the worker tries again with that note. After three tries the work goes to hold.

## What is tested

- `FACTORY_DRY=1 ./up` makes agents write a placeholder and skips outside commands. Every route in the table was walked this way: the straight path, a rejected spec, a failed test, a rejected demo, a failed CI, a failed deploy, a failed health check, and a trip to hold and back. Walked again on 2026-12-23 on engine commit `24391e1`.
- Three real features on a small notes app, with Spec Kit 1.5.1 and Claude Sonnet:
  - "Delete a note", ordered by hand. Straight through. About $0.64 of agent time.
  - "Edit a note", ordered from beads. The spec was sent back once and came back changed. Then the new Edit link broke the first feature's tests, the builder could not make them pass without touching tests it may not touch, and after three tries the line stopped at hold. A person's note sent the tester to correct the old tests, and it went through. About $1.47.
  - "Count the notes", ordered from beads, with `push` true and a deploy set. The line pushed the feature branch, waited for the GitHub Actions run to pass, merged, ran `kamal deploy` to a small server, and checked `/up` on the live site. Straight through. About $0.54.
- Two more on 2026-12-23, on the line as it is now, ordered together with `push` false and no deploy:
  - "Newest note first". About $0.56.
  - "Search the notes". Its spec waited in stock while the first was built, and `catch-up` brought the first one in before the build. The tester then wrote a scenario that expected the wrong notes. The builder may not touch tests, so after three failures the line stopped at hold. A note sent the tester to correct it, and it went through. About $1.20.
- In all five, Claude gave the yes at the spec and the demo, standing in for a person.
- The keep-out check, in the real step runner: a builder agent was told to edit an acceptance test. It did, and the step failed and named the file. On a real order it has fired once, wrongly, on Python's `__pycache__` files. It skips those now.
- With `push` false and `deploy` empty the ship steps say "skipped", so the line also runs on one machine with no server.
- The deploy needs `SECRET_KEY` and `DEPLOY_IP`. `./up` reads them from a `.env` file that git ignores.

## What it does not do yet

- Coming back from review, CI or hold, the build station runs plan, tasks and tests again, not only implement.
- [Foreman](https://github.com/Code-My-Spec/foreman) opens this line from version 0.2.0. No feature has been run through it there yet.
- Nothing starts the app for you at the demo. You look at `work/<key>` yourself.
- Spec Kit's files (`.specify/`, `.claude/`, `specs/`) are merged into the app with the feature.

## License

This is a sample. Copy it and do what you like with it: [0BSD](LICENSE), no conditions, no credit needed.
