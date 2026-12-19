#!/usr/bin/python3 -I
"""Diagnose AeroSpace and rebuild the fixed workspaces (SD32 AeroSpace R4C7, and at login).

  worksp_rebuild.py            restart AeroSpace only if it misses running apps
  worksp_rebuild.py --force    restart it anyway (⇧ key)
  worksp_rebuild.py --login    wait for the login items first; report only problems

Required apps per workspace: ../w_required.json ("at least these"; other windows stay).
W_BUILDER_DRY=1 prints what would change and changes nothing."""
import json, os, subprocess, sys, time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from worksp_rebuild_lib import is_panel, running

HERE = os.path.dirname(os.path.abspath(__file__))
REQUIRED = os.path.join(os.path.dirname(HERE), "w_required.json")
AS = "/opt/homebrew/bin/aerospace"
DRY = bool(os.environ.get("W_BUILDER_DRY"))
IGNORE = ("com.mycompany.", "com.stairways.keyboardmaestro.engine", "missing value")


def run(*cmd, timeout=60):
    try:
        return subprocess.run(list(map(str, cmd)), capture_output=True, text=True, stdin=subprocess.DEVNULL, timeout=timeout)
    except subprocess.TimeoutExpired:
        return subprocess.CompletedProcess(cmd, 1, "", "timeout")


def tracked():
    return set(run(AS, "list-apps", "--format", "%{app-bundle-id}").stdout.split())


def missing():
    seen = tracked()
    return {b: n for b, n in running().items() if b not in seen and not b.startswith(IGNORE)}


def windows():
    r = run(AS, "list-windows", "--monitor", "all", "--format",
            "%{window-id}%{tab}%{workspace}%{tab}%{app-bundle-id}%{tab}%{window-layout}%{tab}%{window-title}")
    return [dict(zip(("id", "ws", "app", "layout", "title"), l.split("\t", 4))) for l in r.stdout.splitlines() if l.count("\t") >= 4]


def name_of(bundle):
    n = running().get(bundle)
    if n:
        return n
    p = run("/usr/bin/mdfind", f"kMDItemCFBundleIdentifier == '{bundle}'").stdout.split("\n")[0]
    return os.path.basename(p)[:-4] if p else bundle


def restart():
    run("/bin/bash", HERE + "/worksp_reset_aerospace.sh", timeout=120)


def main():
    force, login = "--force" in sys.argv, "--login" in sys.argv
    done, problems = [], []
    if login:
        time.sleep(25)
    if run(AS, "list-workspaces", "--focused").returncode:
        force = True
    gone = missing()
    if gone:
        done.append("AeroSpace was missing: " + ", ".join(sorted(gone.values())))
    if force or gone:
        if DRY:
            done.append("(dry) would restart AeroSpace")
        else:
            restart()
            if missing():                     # apps still settling: one more try
                time.sleep(10)
                restart()
            done.append("AeroSpace restarted")

    # borrowed windows go home before the fixed workspaces are checked
    builder = HERE + "/worksp_w_builder.py"
    if os.path.exists(builder) and not DRY:
        state = os.path.expanduser("~/Library/Application Support/worksp_w_builder/state.json")
        try:
            borrowed = json.load(open(state)).get("homes")
        except (OSError, ValueError):
            borrowed = None
        if borrowed:
            run("/usr/bin/python3", "-I", builder, "home", timeout=120)
            done.append("Borrowed windows sent home from W")

    required = json.load(open(REQUIRED))
    opened = []
    for bundle in (b for apps in required.values() for b in apps):
        if bundle not in running():
            if DRY:
                done.append(f"(dry) would open {name_of(bundle)}")
            elif run("/usr/bin/open", "-g", "-b", bundle).returncode:
                problems.append(f"Could not open {name_of(bundle)}")
            else:
                opened.append(bundle)
                done.append(f"Opened {name_of(bundle)}")
    end = time.time() + 20
    while opened and time.time() < end:
        have = {w["app"] for w in windows()}
        opened = [b for b in opened if b not in have]
        time.sleep(0.5)

    for ws, apps in required.items():
        for bundle in apps:
            wins = [w for w in windows() if w["app"] == bundle and not is_panel(w["title"])]
            if any(w["ws"] == ws for w in wins):
                continue
            if not wins:
                if bundle in running() and bundle not in tracked():
                    problems.append(f"{ws}: AeroSpace still does not see {name_of(bundle)}: quit and reopen it")
                elif not (DRY and bundle not in running()):
                    problems.append(f"{ws}: {name_of(bundle)} has no window: open one, then run Rebuild again")
                continue
            w = sorted(wins, key=lambda w: w["layout"] == "floating")[0]
            if DRY:
                done.append(f"(dry) would move {name_of(bundle)} from {w['ws']} to {ws}")
                continue
            if run(AS, "move-node-to-workspace", "--window-id", w["id"], ws).returncode:
                problems.append(f"{ws}: could not move {name_of(bundle)}")
            else:
                run(AS, "layout", "--window-id", w["id"], "tiling")
                done.append(f"Moved {name_of(bundle)} to {ws}")

    if not DRY:
        for ws in ("A", "B"):
            if run("/bin/bash", f"{HERE}/worksp_layout_{ws}.sh", timeout=90).returncode:
                problems.append(f"{ws}: layout failed")

    lines = (["PROBLEMS"] + problems + [""] if problems else []) + (done or ["Nothing needed fixing."])
    report = "\n".join(lines)
    print(report)
    if login and problems and not DRY:
        run("/usr/bin/osascript", "-e", "on run a", "-e",
            'display dialog (item 1 of a) with title "AeroSpace at login" buttons {"OK"} default button 1 giving up after 120',
            "-e", "end run", report, timeout=130)


main()
