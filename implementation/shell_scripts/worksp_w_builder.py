#!/usr/bin/python3 -I
"""Spontaneous workspace on W (SD32 "AeroSpace" profile, 2026-12-16).

  worksp_w_builder.py <verb> [argument]
    pick <bundle-id>     add the app to the list, or take it out again
    more <bundle-id>     add one more window of an app already in the list
    other                print the list of all apps (for Prompt With List)
    choose <value>       act on the line chosen in a Prompt With List
    build                move the listed windows to W and lay them out
    clear                empty the list
    home                 send every borrowed window back where it came from
    layout <name>        columns | rows | mainstack | grid | tabs   (focused workspace)
    balance | reload
    go <ws> | send <ws>  switch to a workspace | send the front window there
    nudge <left|right>   move the front window
    recipes              print the saved recipes (for Prompt With List), or ask for a name if there is none
    save                 ask for a name and save the current list + layout
    paint | show         repaint the app keys | print the state

Output on stdout is either empty or "value__label" lines that KM shows in Prompt With List.
State: ~/Library/Application Support/worksp_w_builder/state.json
W_BUILDER_DRY=1 prints the AeroSpace commands instead of running those that change anything."""
import glob, json, os, plistlib, subprocess, sys, time

AS = "/opt/homebrew/bin/aerospace"
HERE = os.path.dirname(os.path.abspath(__file__))
STATE_DIR = os.path.expanduser("~/Library/Application Support/worksp_w_builder")
STATE = STATE_DIR + "/state.json"
RECIPES = os.path.join(os.path.dirname(HERE), "w_recipes.json")
ICONS = "/Users/tsukadjed/Library/CloudStorage/Dropbox/Automation/StreamDeck_organiser/implementation/icons"
KEYS = ICONS + "/aerospace_keys.json"        # {bundle id: key id}, written by sd_build_aerospace_keys.py
DRY = bool(os.environ.get("W_BUILDER_DRY"))
WS = "W"
NEVER = {"com.stairways.keyboardmaestro.engine", "us.zoom.xos", "com.elgato.StreamDeck"}
LAYOUTS = ("columns", "rows", "mainstack", "grid", "tabs")
MAIN_WIDTH = 2000                            # main window in main + stack, on the 3440 pt LG


def load():
    try:
        st = json.load(open(STATE))
    except (OSError, ValueError):
        st = {}
    st.setdefault("cart", [])                # [{"app": bundle, "wid": int|None, "title": str}]
    st.setdefault("homes", {})               # {wid: {"ws": letter, "floating": bool}}
    st.setdefault("layout", "columns")
    return st


def save(st):
    if DRY:
        return
    os.makedirs(STATE_DIR, exist_ok=True)
    json.dump(st, open(STATE, "w"), indent=1, ensure_ascii=False)


def say(text):
    subprocess.run(["/usr/bin/osascript", "-e", "on run a", "-e", 'display notification (item 1 of a) with title "W builder"',
                    "-e", "end run", text], capture_output=True)
    print(text, file=sys.stderr)


def aero(*args, change=True):
    if DRY and change:
        print("aerospace", *args, file=sys.stderr)
        return True
    r = subprocess.run([AS, *map(str, args)], capture_output=True, text=True, stdin=subprocess.DEVNULL, timeout=10)
    return r.returncode == 0


def windows(*where):
    """[{id, ws, app, name, layout, title}] of the windows AeroSpace tracks."""
    fmt = "%{window-id}%{tab}%{workspace}%{tab}%{app-bundle-id}%{tab}%{app-name}%{tab}%{window-layout}%{tab}%{window-title}"
    r = subprocess.run([AS, "list-windows", *(where or ("--monitor", "all")), "--format", fmt],
                       capture_output=True, text=True, timeout=10)
    out = []
    for line in r.stdout.splitlines():
        f = line.split("\t", 5)
        if len(f) == 6:
            out.append({"id": int(f[0]), "ws": f[1], "app": f[2], "name": f[3], "layout": f[4], "title": f[5]})
    return out


def focused_ws():
    return subprocess.run([AS, "list-workspaces", "--focused"], capture_output=True, text=True, timeout=10).stdout.strip()


def app_windows(bundle):
    return [w for w in windows() if w["app"] == bundle]


def app_name(bundle):
    w = app_windows(bundle)
    return w[0]["name"] if w else installed().get(bundle, bundle)


def installed():
    apps = {}
    for pattern in ("/Applications/*.app", "/Applications/*/*.app", "/System/Applications/*.app",
                    "/System/Applications/Utilities/*.app", os.path.expanduser("~/Applications/*.app")):
        for path in glob.glob(pattern):
            try:
                info = plistlib.load(open(path + "/Contents/Info.plist", "rb"))
                apps.setdefault(info["CFBundleIdentifier"], os.path.basename(path)[:-4])
            except Exception:
                pass
    apps["com.apple.finder"] = "Finder"
    return apps


def clean(text):
    return " ".join(text.replace("__", "_").split()) or "(no title)"


# ---------------------------------------------------------------- list

def paint(st):
    """Lit icon with its position number on the keys of listed apps, plain icon on the others."""
    try:
        keys = json.load(open(KEYS))
    except OSError:
        return
    order = []
    for e in st["cart"]:
        if e["app"] not in order:
            order.append(e["app"])
    acts = []
    for n, (bundle, kid) in enumerate(sorted(keys.items())):
        pos = order.index(bundle) + 1 if bundle in order else 0
        path = f"{ICONS}/aerospace_lit/{min(pos, 8)}/{kid}.png" if pos else f"{ICONS}/aerospace/{kid}.png"
        if os.path.exists(path):
            acts.append({"ActionUID": 300_700_000 + n, "ButtonID": kid, "MacroActionType": "StreamDeckSetImage",
                         "FromType": "File", "Path": path})
    if DRY or not acts:
        return
    # detached: the KM macro that runs this script must not wait on the engine that is waiting on it
    subprocess.Popen(["/usr/bin/osascript", "-e", "on run a", "-e",
                      'tell application "Keyboard Maestro Engine" to do script (item 1 of a)', "-e", "end run",
                      plistlib.dumps(acts).decode()], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                     stderr=subprocess.DEVNULL, start_new_session=True)


def add(st, bundle, win=None):
    st["cart"].append({"app": bundle, "wid": win["id"] if win else None, "title": win["title"] if win else ""})


def window_menu(wins):
    for w in sorted(wins, key=lambda w: w["title"].lower()):
        print(f"win:{w['id']}__{clean(w['name'])} · {clean(w['title'])}   [{w['ws']}]")


def pick(st, bundle, more=False):
    if not more and any(e["app"] == bundle for e in st["cart"]):
        st["cart"] = [e for e in st["cart"] if e["app"] != bundle]
        return
    listed = {e["wid"] for e in st["cart"]}
    wins = [w for w in app_windows(bundle) if w["id"] not in listed]
    if len(wins) > 1:
        window_menu(wins)
    elif wins:
        add(st, bundle, wins[0])
    elif any(e["app"] == bundle for e in st["cart"]):
        say(f"No other window of {app_name(bundle)}")
    else:
        add(st, bundle)                      # not running or no window: opened at build time


def other():
    wins = windows()
    counts = {}
    for w in wins:
        counts[w["app"]] = counts.get(w["app"], 0) + 1
    apps = installed()
    for w in wins:
        apps.setdefault(w["app"], w["name"])
    for bundle in sorted(apps, key=lambda b: (b not in counts, apps[b].lower())):
        if bundle not in NEVER:
            n = counts.get(bundle, 0)
            tail = f"   ({n} window{'s' * (n > 1)})" if n else ""
            print(f"app:{bundle}__{clean(apps[bundle])}{tail}")


# ---------------------------------------------------------------- layouts

def positions():
    js = ("ObjC.import('CoreGraphics');const i=ObjC.deepUnwrap(ObjC.castRefToObject($.CGWindowListCopyWindowInfo(0,0)));"
          "const o={};i.forEach(w=>o[w.kCGWindowNumber]=[w.kCGWindowBounds.X,w.kCGWindowBounds.Y]);JSON.stringify(o)")
    r = subprocess.run(["/usr/bin/osascript", "-l", "JavaScript", "-e", js], capture_output=True, text=True)
    try:
        return {int(k): tuple(v) for k, v in json.loads(r.stdout).items()}
    except ValueError:
        return {}


def arrange(ws, name, ids):
    """Lay out the windows ids of workspace ws, left to right / in reading order."""
    ids = list(ids)
    if not ids:
        return
    for i in ids:
        aero("layout", "--window-id", i, "tiling")
    aero("flatten-workspace-tree", "--workspace", ws)
    root = {"rows": "v_tiles", "tabs": "h_accordion"}.get(name, "h_tiles")
    if not aero("layout", "--workspace", ws, "--root", root):
        aero("layout", "--window-id", ids[0], root)
    n = len(ids)
    if name == "grid" and n >= 4:            # reading order: top row first, then bottom row
        half = (n + 1) // 2
        order = [ids[i] for col in range(half) for i in (col, col + half) if i < n]
    else:
        order = ids
    forward = "down" if name == "rows" else "right"
    for i in order:                          # push each to the far end in turn = final order
        for _ in range(25):
            if DRY or not aero("move", "--window-id", i, "--boundaries-action", "fail", forward):
                break
    if name == "mainstack" and n >= 3:
        aero("join-with", "--window-id", order[2], "left")
        for i in order[3:]:
            aero("move", "--window-id", i, "left")
        aero("layout", "--window-id", order[1], "v_tiles")
    elif name == "grid" and n >= 3:
        for k in range(1, n, 2):             # join each pair into one column
            aero("join-with", "--window-id", order[k], "left")
    aero("balance-sizes", "--workspace", ws)
    if name == "mainstack" and n >= 2:
        aero("resize", "--window-id", order[0], "width", MAIN_WIDTH)
    aero("focus", "--window-id", ids[0])


def layout(st, name):
    if name not in LAYOUTS:
        sys.exit("unknown layout " + name)
    st["layout"] = name
    ws = focused_ws()
    wins = [w for w in windows("--workspace", ws) if w["layout"] != "floating" and w["app"] not in NEVER]
    if not wins:
        return say(f"No tiled window on {ws}")
    pos = positions()
    ids = [w["id"] for w in sorted(wins, key=lambda w: pos.get(w["id"], (0, 0)))]
    if ws == WS:                             # on W the order of the list wins
        listed = [e["wid"] for e in st["cart"] if e["wid"] in ids]
        ids = listed + [i for i in ids if i not in listed]
    arrange(ws, name, ids)


# ---------------------------------------------------------------- build and home

def resolve(entry, taken):
    """The window of a list entry: same id, else same title, else any window of the app."""
    wins = [w for w in app_windows(entry["app"]) if w["id"] not in taken]
    for test in (lambda w: w["id"] == entry["wid"], lambda w: entry["title"] and w["title"] == entry["title"], lambda w: True):
        for w in wins:
            if test(w):
                return w
    return None


def launch(bundle, taken):
    if DRY:
        print("open -b", bundle, file=sys.stderr)
        return None
    if bundle == "com.apple.finder":
        subprocess.run(["/usr/bin/osascript", "-e", 'tell application "Finder" to make new Finder window'], capture_output=True)
    else:
        subprocess.run(["/usr/bin/open", "-b", bundle], capture_output=True)
    for _ in range(40):
        time.sleep(0.25)
        for w in app_windows(bundle):
            if w["id"] not in taken:
                return w
    return None


def send_home(st, ids):
    present = {w["id"] for w in windows()}
    n, back = 0, set()
    for wid in ids:
        h = st["homes"].pop(str(wid), None)
        if h is None or wid not in present:
            continue
        aero("move-node-to-workspace", "--window-id", wid, h["ws"])
        aero("layout", "--window-id", wid, "floating" if h["floating"] else "tiling")
        back.add(h["ws"])
        n += 1
    # A and B have a fixed layout that AeroSpace only re-applies on a workspace change: put it back now
    for ws in sorted(back):
        script = f"{HERE}/worksp_layout_{ws}.sh"
        if os.path.exists(script) and not DRY:
            subprocess.run(["/bin/bash", script], capture_output=True, stdin=subprocess.DEVNULL, timeout=60)
    return n


def build(st):
    if not st["cart"]:
        return say("The list is empty: press app keys first")
    taken, wins, missing = set(), [], []
    for e in st["cart"]:
        w = resolve(e, taken) or launch(e["app"], taken)
        if w is None:
            missing.append(app_name(e["app"]))
            continue
        e.update(wid=w["id"], title=w["title"])
        taken.add(w["id"])
        wins.append(w)
    if not wins:
        return say("No window found for: " + ", ".join(missing))
    send_home(st, [int(i) for i in st["homes"] if int(i) not in taken])   # leftovers of the previous build
    for w in wins:
        if w["ws"] != WS:
            st["homes"][str(w["id"])] = {"ws": w["ws"], "floating": w["layout"] == "floating"}
            aero("move-node-to-workspace", "--window-id", w["id"], WS)
    save(st)                                  # homes are safe even if the layout step fails
    aero("workspace", WS)
    arrange(WS, st["layout"], [w["id"] for w in wins])
    if missing:
        say("Could not open: " + ", ".join(missing))


def home(st):
    n = send_home(st, [int(i) for i in st["homes"]])
    st["cart"], st["homes"] = [], {}
    say(f"{n} window(s) sent home" if n else "Nothing to send home")


# ---------------------------------------------------------------- recipes

def recipes():
    try:
        return json.load(open(RECIPES))
    except (OSError, ValueError):
        return {}


def save_recipe(st):
    if not st["cart"]:
        return say("The list is empty: nothing to save")
    r = subprocess.run(["/usr/bin/osascript", "-e", "tell me to activate", "-e",
                        'text returned of (display dialog "Name of this recipe:" default answer "" with title "W builder")'],
                       capture_output=True, text=True)
    name = clean(r.stdout.strip()) if r.stdout.strip() else ""
    if not name:
        return
    all_ = recipes()
    all_[name] = {"layout": st["layout"], "apps": [{"app": e["app"], "title": e["title"]} for e in st["cart"]]}
    json.dump(all_, open(RECIPES, "w"), indent=1, ensure_ascii=False)
    say(f"Recipe saved: {name}")


def choose(st, value):
    kind, _, arg = value.partition(":")
    if kind == "app":
        pick(st, arg)
    elif kind == "win":
        for w in windows():
            if w["id"] == int(arg):
                add(st, w["app"], w)
    elif kind == "save":
        save_recipe(st)
    elif kind == "recipe" and arg in recipes():
        r = recipes()[arg]
        st["layout"] = r["layout"]
        st["cart"] = [{"app": a["app"], "wid": None, "title": a["title"]} for a in r["apps"]]
        build(st)


def main():
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    verb, arg = sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else ""
    st = load()
    if verb == "pick":
        pick(st, arg)
    elif verb == "more":
        pick(st, arg, more=True)
    elif verb == "other":
        return other()
    elif verb == "choose":
        choose(st, arg)
    elif verb == "build":
        build(st)
    elif verb == "clear":
        st["cart"] = []
    elif verb == "home":
        home(st)
    elif verb == "layout":
        layout(st, arg)
    elif verb == "balance":
        aero("balance-sizes", "--workspace", focused_ws())
    elif verb == "reload":
        say("AeroSpace config reloaded" if aero("reload-config") else "AeroSpace reload failed")
    elif verb == "go":
        aero("workspace", arg)
    elif verb == "send":
        aero("move-node-to-workspace", arg)
    elif verb == "nudge":
        aero("move", arg)
    elif verb == "recipes":
        names = sorted(recipes())
        if not names and not st["cart"]:
            say("No recipe yet: pick apps first, then press Recipes to save them")
        elif not names:
            return save_recipe(st)           # nothing to choose from: go straight to the name prompt
        elif st["cart"]:
            print("save:__＋ Save the current apps as a new recipe…")
        for name in names:
            apps = ", ".join(a["app"].rsplit(".", 1)[-1] for a in recipes()[name]["apps"])
            print(f"recipe:{name}__{name}   ({apps})")
        return
    elif verb == "save":
        return save_recipe(st)
    elif verb == "show":
        return print(json.dumps(st, indent=1, ensure_ascii=False))
    elif verb != "paint":
        sys.exit("unknown verb " + verb)
    save(st)
    paint(st)


main()
