# The community shelf

Apps made by PaneOS users. Each folder is one app. Once a pull request here is accepted, the app is in everyone's Assistant, under
**Apps > Made by PaneOS users**, within half an hour.

The easy way to add one is **Assistant > Create**: describe it, let the AI write it, try it, and press **Share**. To improve an app that is
here, install it and press **Improve**.

## Rules

1. **Open code.** Everything the app runs is in its folder here, readable, under an open license (GPL-3.0-or-later, MIT, Apache-2.0,
   BSD-3-Clause, MPL-2.0 or CC0-1.0). No compiled, packed or minified code.
2. **Open dependencies.** An app uses only what ships with PaneOS: Python's standard library, GTK 3 (`gi`) and `cairo`. Anything else has to be
   in the app's folder as source, with its license, and is checked like the rest.
3. **Nothing hidden.** No code that is generated, decoded, downloaded or started from outside: no `eval`, `exec`, `subprocess`, `ctypes`, `pickle`
   or `importlib`.
4. **Says what it uses.** `app.json` lists permissions (`network`, `files`, `sound`) and, for the internet, every site. The sandbox gives the
   app nothing else: without `files` it can't see personal files, and without `network` it has no internet.
5. **One purpose, honestly named.** No copies of other apps' names or logos, no ads, no tracking.

The first four are checked by `paneos-app check FOLDER`, on the maker's computer and again on GitHub, where apps are also scanned for malware and
security holes. A person reads every app before it is accepted. Scans can miss things: a sandbox and a careful reader are why they aren't the only
protection.

## What an app is

| File | |
|---|---|
| `app.json` | name, summary, version, author, license, permissions, hosts |
| `main.py` | the program |
| `icon.svg` | its icon |
| `README.md` | what it does and how to use it |

Flathub, the big app store in the Assistant, is separate. It doesn't accept submissions prepared by AI, so apps made with Create belong here.
