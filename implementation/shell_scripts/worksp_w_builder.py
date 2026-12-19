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
    press <slot>         build the recipe on that key (an empty key opens Compose)
    store <slot>         save what is on W now as that key's recipe (asks for a name)
    compose-data         print the JSON the Compose prompt shows
    compose-apply <json> act on the prompt's answer; prints "again" to reopen it
    paint | show         redraw the recipe keys | print the state
    redraw               switch the deck away and back, so changed pictures show

Recipes are a list of apps (left to right) and a layout: ../w_recipes.json, by key slot 1-12.

Output on stdout is either empty or "value__label" lines that KM shows in Prompt With List.
State: ~/Library/Application Support/worksp_w_builder/state.json
W_BUILDER_DRY=1 prints the AeroSpace commands instead of running those that change anything."""
import glob, json, os, plistlib, subprocess, sys, tempfile, time

AS = "/opt/homebrew/bin/aerospace"
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from worksp_rebuild_lib import is_panel, running
STATE_DIR = os.path.expanduser("~/Library/Application Support/worksp_w_builder")
STATE = STATE_DIR + "/state.json"
RECIPES = os.path.join(os.path.dirname(HERE), "w_recipes.json")
ICONS = "/Users/tsukadjed/Library/CloudStorage/Dropbox/Automation/StreamDeck_organiser/implementation/icons"
RECIPE_ICONS = ICONS + "/aerospace_recipes"
REQUIRED = os.path.join(os.path.dirname(HERE), "w_required.json")
MACROS = os.path.join(os.path.dirname(HERE), "w_macros.json")     # {"compose": uid}
SLOTS = {n: k for n, k in enumerate([f"R323C{c}" for c in range(91, 99)] + [f"R324C{c}" for c in range(92, 96)], 1)}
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

def draw(slots=None):
    """Draw the images of the recipe keys (all of them by default)."""
    all_ = recipes()
    spec = []
    for n in slots or SLOTS:
        r = all_.get(str(n), {})
        spec.append({"path": f"{RECIPE_ICONS}/{SLOTS[n]}.png", "slot": n, "name": r.get("name", ""), "apps": r.get("apps", [])})
    with tempfile.NamedTemporaryFile("w", suffix=".json") as f:
        json.dump(spec, f)
        f.flush()
        subprocess.run(["/usr/bin/swift", f"{HERE}/worksp_recipe_icons.swift", f.name], capture_output=True, check=True, timeout=90,
                       env={"HOME": os.path.expanduser("~"), "PATH": "/usr/bin:/bin"})   # python3 would pass its own SDKROOT


def paint(st=None, slots=None):
    """Redraw recipe keys and put the images on the deck."""
    draw(slots)
    acts = []
    for n in slots or SLOTS:
        kid = SLOTS[n]
        acts.append({"ActionUID": 300_700_000 + n, "ButtonID": kid, "MacroActionType": "StreamDeckSetImage",
                     "FromType": "File", "Path": f"{RECIPE_ICONS}/{kid}.png"})
    if DRY:
        return
    # detached: the KM macro that runs this script must not wait on the engine that is waiting on it
    engine(plistlib.dumps(acts).decode())


def engine(script):
    subprocess.Popen(["/usr/bin/osascript", "-e", "on run a", "-e",
                      'tell application "Keyboard Maestro Engine" to do script (item 1 of a)', "-e", "end run", script],
                     stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)


def redraw():
    """The deck does not redraw a changed picture that is on screen: switch the SD32 to another profile and back.
    Detached, after a short wait, so the pictures are set first and KM does not wait."""
    switch = f'"{HERE}/open-dummy-profile.sh"'
    cmd = f"sleep 1.5; {switch} s13_KeyboardMaestroProfile; sleep 0.5; {switch} s23_AeroSpace"
    if DRY:
        return print("redraw:", cmd, file=sys.stderr)
    env = {k: v for k, v in os.environ.items() if k != "KMVAR_sdeck_dummyAppName"}   # the switcher prefers it to its argument
    subprocess.Popen(["/bin/bash", "-c", cmd], env=env, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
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


def bounds():
    """{window id: (x, y, width)} on screen."""
    js = ("ObjC.import('CoreGraphics');const i=ObjC.deepUnwrap(ObjC.castRefToObject($.CGWindowListCopyWindowInfo(0,0)));"
          "const o={};i.forEach(w=>{const b=w.kCGWindowBounds;o[w.kCGWindowNumber]=[b.X,b.Y,b.Width]});JSON.stringify(o)")
    r = subprocess.run(["/usr/bin/osascript", "-l", "JavaScript", "-e", js], capture_output=True, text=True)
    try:
        return {int(k): tuple(v) for k, v in json.loads(r.stdout).items()}
    except ValueError:
        return {}


def columns_of(wins, where):
    """Group windows into screen columns: ([[window, ...] top to bottom, ...] left to right, [widths])."""
    cols = []
    for w in sorted(wins, key=lambda w: where[w["id"]][:2]):
        x = where[w["id"]][0]
        if cols and abs(where[cols[-1][0]["id"]][0] - x) <= 10:
            cols[-1].append(w)
        else:
            cols.append([w])
    for c in cols:
        c.sort(key=lambda w: where[w["id"]][1])
    return cols, [int(where[c[0]["id"]][2]) for c in cols]


def arrange(ws, name, ids, cols=None, widths=None):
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
    if cols and sum(cols) == n:              # a saved arrangement: ids are column by column, top to bottom
        name = "saved"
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
    if name == "saved":
        start = 0
        for size in cols:
            if size > 1:
                aero("join-with", "--window-id", order[start + 1], "left")
                for i in order[start + 2:start + size]:
                    aero("move", "--window-id", i, "left")
                aero("layout", "--window-id", order[start], "v_tiles")
            start += size
    elif name == "mainstack" and n >= 3:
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
    if name == "saved" and widths and len(widths) == len(cols):
        for _ in range(2):                   # each resize moves the others: two passes settle it
            start = 0
            for size, width in zip(cols[:-1], widths):
                aero("resize", "--window-id", order[start], "width", width)
                start += size
    aero("focus", "--window-id", ids[0])


def layout(st, name):
    if name not in LAYOUTS:
        sys.exit("unknown layout " + name)
    st["layout"] = name
    st["columns"] = st["widths"] = None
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
    wins = sorted((w for w in app_windows(entry["app"]) if w["id"] not in taken), key=lambda w: (is_panel(w["title"]), w["ws"] != WS))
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
        return say("No app chosen")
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
    arrange(WS, st["layout"], [w["id"] for w in wins], None if missing else st.get("columns"), st.get("widths"))
    if missing:
        say("Could not place: " + ", ".join(missing) + " (no window AeroSpace can see; try Rebuild)")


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


def recipes_write(all_):
    if not DRY:
        json.dump(all_, open(RECIPES, "w"), indent=1, ensure_ascii=False)


def arrangement(layout_, apps):
    """The saved columns of a recipe with the same apps and layout, so Compose does not lose them."""
    for r in recipes().values():
        if r["apps"] == apps and r["layout"] == layout_ and r.get("columns"):
            return {"columns": r["columns"], "widths": r.get("widths")}
    return {}


def set_recipe(slot, name, layout_, apps, extra=None):
    all_ = recipes()
    all_[str(slot)] = {"name": name, "layout": layout_, "apps": apps,
                       **(extra if extra is not None else arrangement(layout_, apps))}
    recipes_write(all_)
    paint(slots=[slot])
    say(f"Recipe {slot} saved: {name}")


def on_w(st):
    """(apps tiled on W, column sizes, column widths). The arrangement is read from the screen, so only when W is
    visible and not in tabs; otherwise the list order, with no arrangement."""
    wins = [w for w in windows("--workspace", WS) if w["layout"] != "floating" and w["app"] not in NEVER
            and not is_panel(w["title"])]
    listed = [e["wid"] for e in st["cart"]]
    wins.sort(key=lambda w: listed.index(w["id"]) if w["id"] in listed else len(listed))
    if focused_ws() == WS and not any("accordion" in w["layout"] for w in wins):
        where = bounds()
        if all(w["id"] in where for w in wins):
            cols, widths = columns_of(wins, where)
            return [w["app"] for c in cols for w in c], [len(c) for c in cols], widths
    return [w["app"] for w in wins], None, None


def ask_name(slot, default, old):
    text = f"Name of the recipe for key {slot}:" + (f"\n\nThis replaces “{old}”." if old else "")
    r = subprocess.run(["/usr/bin/osascript", "-e", "on run a", "-e", "tell me to activate", "-e",
                        'text returned of (display dialog (item 1 of a) default answer (item 2 of a) with title "W builder" '
                        'buttons {"Cancel", "Save"} default button 2 cancel button 1)', "-e", "end run", text, default],
                       capture_output=True, text=True)
    return clean(r.stdout.strip()) if r.stdout.strip() else ""


def store(st, slot):
    apps, cols, widths = on_w(st)
    if not apps:
        return say("Nothing tiled on W to save")
    old = recipes().get(str(slot), {}).get("name", "")
    name = ask_name(slot, old or " + ".join(app_name(a) for a in apps)[:30], old)
    if name:
        set_recipe(slot, name, st["layout"], apps, {"columns": cols, "widths": widths} if cols else {})
        redraw()


def press(st, slot):
    r = recipes().get(str(slot))
    if not r:
        try:
            uid = json.load(open(MACROS))["compose"]
        except (OSError, ValueError, KeyError):
            return say(f"Key {slot} is empty")
        return engine(uid)
    st["layout"] = r["layout"]
    st["columns"], st["widths"] = r.get("columns"), r.get("widths")
    st["cart"] = [{"app": a, "wid": None, "title": ""} for a in r["apps"]]
    build(st)


# ---------------------------------------------------------------- Compose prompt

def compose_data(st):
    seen = windows()
    live = running()
    known = subprocess.run([AS, "list-apps", "--format", "%{app-bundle-id}"], capture_output=True, text=True).stdout.split()
    apps = []
    for bundle, name in sorted(live.items(), key=lambda x: x[1].lower()):
        if bundle in NEVER or bundle.startswith("com.mycompany."):
            continue
        wins = [{"id": w["id"], "title": w["title"], "ws": w["ws"]} for w in seen if w["app"] == bundle]
        apps.append({"app": bundle, "name": name, "tracked": bundle in known, "windows": wins})
    try:
        required = json.load(open(REQUIRED))
    except (OSError, ValueError):
        required = {}
    names = installed()
    names.update(live)
    ids = {a for r in recipes().values() for a in r["apps"]} | {a for v in required.values() for a in v}
    return {"apps": apps, "layout": st["layout"], "recipes": recipes(), "required": required,
            "names": {b: names.get(b, b) for b in ids}, "slots": len(SLOTS),
            "cart": [e["app"] for e in st["cart"]] if st["homes"] else []}


def compose_apply(st, raw):
    """Act on the prompt's answer. Returns True when the prompt should open again."""
    if not raw.strip():
        return False
    q = json.loads(raw)
    act = q.get("action")
    chosen = q.get("apps", [])                      # [{"app": bundle, "wid": int|None}]
    if act == "build":
        st["layout"] = q["layout"]
        st["cart"] = [{"app": a["app"], "wid": a.get("wid"), "title": ""} for a in chosen]
        kept = arrangement(st["layout"], [a["app"] for a in chosen])
        st["columns"], st["widths"] = kept.get("columns"), kept.get("widths")
        build(st)
        return False
    if act == "save":
        set_recipe(int(q["slot"]), clean(q["name"]), q["layout"], [a["app"] for a in chosen])
        return True
    if act == "delete":
        all_ = recipes()
        all_.pop(str(q["slot"]), None)
        recipes_write(all_)
        paint(slots=[int(q["slot"])])
        return True
    if act == "rename":
        all_ = recipes()
        all_[str(q["slot"])]["name"] = clean(q["name"])
        recipes_write(all_)
        paint(slots=[int(q["slot"])])
        return True
    if act == "move":                               # swap two keys
        a, b = str(q["slot"]), str(q["to"])
        all_ = recipes()
        ra, rb = all_.pop(a, None), all_.pop(b, None)
        if ra:
            all_[b] = ra
        if rb:
            all_[a] = rb
        recipes_write(all_)
        paint(slots=[int(a), int(b)])
        return True
    if act == "required":
        if not DRY:
            json.dump(q["required"], open(REQUIRED, "w"), indent=1)
        return True
    if act == "home":
        home(st)
        return False
    if act == "rebuild":
        r = subprocess.run(["/usr/bin/python3", "-I", f"{HERE}/worksp_rebuild.py"], capture_output=True, text=True, timeout=300)
        say(r.stdout.strip()[:200] or "Rebuild finished")
        return True
    return False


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
    elif verb == "press":
        press(st, int(arg))
    elif verb == "store":
        store(st, int(arg))
    elif verb == "redraw":
        return redraw()
    elif verb == "compose-data":
        return print(json.dumps(compose_data(st), ensure_ascii=False))
    elif verb == "compose-apply":
        again = compose_apply(st, arg)
        if arg.strip() and json.loads(arg).get("action") in ("save", "delete", "rename", "move"):
            st["redraw"] = True                  # once, when the prompt is finished with: switching would take its focus
        if not again and st.pop("redraw", False):
            redraw()
        save(st)
        return print("again" if again else "")
    elif verb == "show":
        return print(json.dumps(st, indent=1, ensure_ascii=False))
    elif verb != "paint":
        sys.exit("unknown verb " + verb)
    save(st)
    if verb == "paint":
        paint()


main()
