"""Shared by worksp_rebuild.py and worksp_w_builder.py."""
import json, re, subprocess

# helper panels that belong to an app but are not "the app's window"
PANEL = re.compile(r"^(Colou?rs|Text Colou?r|Fonts|Find & Replace|Spelling and Grammar|Replace|Find)$")


def is_panel(title):
    return bool(PANEL.match(title.strip()))


def running():
    """{bundle id: name} of the running regular apps."""
    js = ("ObjC.import('AppKit');const a=$.NSWorkspace.sharedWorkspace.runningApplications;const o={};"
          "for(let i=0;i<a.count;i++){const x=a.objectAtIndex(i);if(x.activationPolicy==0&&!x.bundleIdentifier.isNil())"
          "o[x.bundleIdentifier.js]=x.localizedName.js}JSON.stringify(o)")
    r = subprocess.run(["/usr/bin/osascript", "-l", "JavaScript", "-e", js], capture_output=True, text=True, timeout=30)
    try:
        return json.loads(r.stdout)
    except ValueError:
        return {}
