# Improving PaneOS

PaneOS is meant to be improved by the people who use it, whether or not they write code. **Assistant > Create** takes a wish and suggests, in this order:

1. **An app that already exists.** Nothing to build or look after.
2. **An app of your own.** The AI writes it, you try it, and you can share it on the [community shelf](apps/README.md).
3. **A change to PaneOS**, if it would meaningfully help many people and an app couldn't do it as well.

The third one downloads this repository, lets the AI work on it in a sandbox, runs the changed programs in a window without touching your system, and
opens a pull request under your GitHub name. Create itself is part of PaneOS, so it can be improved the same way.

## By hand

`README.md` says how to build and where things are. Keep changes small, in the style of the code around them, and say who they help.

## What happens to a pull request

GitHub builds the full system for Intel/AMD and ARM, starts it, and checks it like the shelf's apps:

- every package has public source, listed in `sources.txt` with each release
- no package has a known security hole that Ubuntu has already fixed
- the code is scanned for security holes, malware and forgotten passwords
- the pipeline uses only tools pinned to an exact version

A maintainer reads it and decides. Changes to how passwords, permissions, updates or the sandbox work get the closest look.

Found a security problem? Please report it [privately](https://github.com/adclose/paneos/security/advisories/new) rather than in a public issue.
