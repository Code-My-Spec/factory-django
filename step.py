"""Does one step of the Django line. Named in factory.json as hooks.perform.

In, on stdin:   {"step": {...}, "traveler": {...}}
Out, on stdout: {"verdict": "done"}, another verdict, or {} to wait on a person.

FACTORY_DRY=1: agents write a placeholder and outside commands are skipped, so every route can be
walked for nothing. Put a step's name in work/<key>.fail and that step fails once.
"""
import equip
import json, os, pathlib, subprocess, sys

ROOT = pathlib.Path(__file__).resolve().parent
CONFIG = json.loads((ROOT / os.environ.get("DJANGO_LINE_CONFIG", "config.json")).read_text())
APP = (ROOT / CONFIG["app"]).resolve()
DRY = os.environ.get("FACTORY_DRY") == "1"


def sh(command, cwd, check=False):
    out = subprocess.run(command, shell=True, cwd=cwd, capture_output=True, text=True)
    if check and out.returncode != 0:
        raise SystemExit(f"{command}: {(out.stdout + out.stderr)[-800:]}")
    return out


def checked(command, cwd):
    """A check: done if the command exits 0, failed with the end of its output if not."""
    out = sh(command, cwd)
    if out.returncode == 0:
        return {"verdict": "done", "note": out.stdout.strip()[-300:]}
    return {"verdict": "failed", "note": (out.stdout + out.stderr)[-1500:]}


def sent_back(traveler):
    """The latest thing said about this work: a rejection, a failed check, or a person's note clearing a hold."""
    notes = [e.get("note") or "" for e in traveler.get("evidence", [])
             if e.get("verdict") in ("rejected", "failed") or e.get("name") == "fix"]
    return notes[-1] if notes else ""


def agent(step, traveler, tree):
    prompt = (ROOT / "prompts" / f"{step}.md").read_text().format(
        request=traveler.get("note") or traveler["key"], key=traveler["key"], stack=CONFIG["stack"],
        tests=CONFIG["tests"], test=CONFIG["test"],
        sent_back=sent_back(traveler) or "Nothing was sent back.")
    if DRY:
        (tree / f"dry-{step}.txt").write_text(prompt)
        return {"verdict": "done", "note": "dry run"}
    tooling = ROOT / "tooling" / ("tester" if step == "tests" else "builder")
    before = equip.snapshot(tooling, tree)
    out = subprocess.run(equip.command(tooling), input=prompt, text=True, cwd=tree, capture_output=True)
    if out.returncode != 0:
        raise SystemExit(f"{step}: the agent stopped: {(out.stdout + out.stderr)[-800:]}")
    kept_out = equip.broke(tooling, tree, before)
    if kept_out:
        return {"verdict": "failed", "note": "Changed files this worker may not change: " + ", ".join(kept_out)
                + ". Put them back as they were and solve it another way."}
    return {"verdict": "done", "note": f"${json.loads(out.stdout).get('total_cost_usd', 0):.2f}"}


def kit(traveler, tree):
    """A worktree for this feature, off the app's base branch, with Spec Kit set up in it."""
    if not tree.exists():
        sh(f"git worktree add -b feature/{traveler['key']} '{tree}' {CONFIG['base']}", APP, check=True)
    if not DRY and not (tree / ".specify").exists():
        sh("specify init --here --force --non-interactive --integration claude --script sh", tree, check=True)
    return {"verdict": "done"}


def catch_up(traveler, tree):
    """Commits what is there, then brings in what landed on the base branch while the spec sat in stock."""
    sh(f"git add -A && git commit -q -m 'Spec {traveler['key']}'", tree)  # nothing to commit is fine
    out = checked(f"git merge -q --no-edit {CONFIG['base']}", tree)
    if out["verdict"] == "failed":
        sh("git merge --abort", tree)
    return out


def ci(traveler, tree):
    """Commits the feature, pushes its branch, waits for the run GitHub starts for it, and says whether it passed."""
    key = traveler["key"]
    sh(f"git add -A && git commit -q -m 'Build {key}'", tree)  # nothing to commit is fine
    if not CONFIG["push"] or DRY:
        return {"verdict": "done", "note": "skipped: nothing is pushed"}
    sh(f"git push -q -f origin feature/{key}", tree, check=True)
    sha = sh("git rev-parse HEAD", tree).stdout.strip()
    find = f"gh run list --commit {sha} --json databaseId --jq '.[0].databaseId'"
    for _ in range(30):
        run = sh(find, APP).stdout.strip()
        if run:
            return checked(f"gh run watch {run} --exit-status", APP)
        sh("sleep 5", APP)
    return {"verdict": "failed", "note": f"GitHub started no run for {sha[:7]}"}


def merge(traveler, tree):
    """Only what passed its checks reaches the base branch."""
    key = traveler["key"]
    sh(f"git merge --no-ff -q -m 'Merge feature/{key}' feature/{key}", APP, check=True)
    if CONFIG["push"] and not DRY:
        sh(f"git push -q origin {CONFIG['base']}", APP, check=True)
    return {"verdict": "done", "note": sh("git rev-parse --short HEAD", APP).stdout.strip()}


def outside(name):
    """A step that is one command from config.json, run in the app. Skipped, and said so, when it is not set."""
    def run(traveler, tree):
        if not CONFIG[name] or DRY:
            return {"verdict": "done", "note": f"skipped: no {name} command is set"}
        return checked(CONFIG[name], APP)
    return run


SCRIPTS = {"kit": kit, "catch-up": catch_up, "test": lambda t, tree: checked(CONFIG["test"], tree), "merge": merge, "ci": ci,
           "deploy": outside("deploy"), "health": outside("health")}


def main():
    given = json.load(sys.stdin)
    step, traveler = given["step"], given["traveler"]
    tree = ROOT / "work" / traveler["key"]
    tree.parent.mkdir(exist_ok=True)
    fail = ROOT / "work" / f"{traveler['key']}.fail"
    if DRY and fail.exists() and fail.read_text().strip() == step["name"]:
        fail.unlink()
        return {"verdict": "failed", "note": "made to fail by the dry run"}
    if step["actor"] == "person":
        return {}
    if step["actor"] == "script":
        return SCRIPTS[step["name"]](traveler, tree)
    return agent(step["name"], traveler, tree)


if __name__ == "__main__":
    print(json.dumps(main()))
