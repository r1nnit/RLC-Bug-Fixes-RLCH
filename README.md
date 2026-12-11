# RLC Bug Fixes

> **Works with any launcher or mod:** the normal game, [RLC Hub Addon Manager](https://github.com/Dizuyte/RLC-Hub-Addon-Manager) by Milan, RLCareer Overhaul, RL Career+ and others.

Fixes for bugs in **RL Career Hub 0.2.0-beta.38** that stop people from playing. By r1nnit, MIT license.

## What it fixes
1. **"Start next season" does nothing** (`Cannot read properties of undefined (reading 'mvps')`). A player without season stats crashed the season MVP check. They now get an empty set of stats just before the new season starts.
2. **Career match never starts** (`UnicodeEncodeError: 'charmap' codec can't encode character`). The match launcher crashed printing a name with a letter like "ė". It now prints "?" in its log instead.
3. **Epic: drills never load, game stuck on "Press any button"**. Epic's own copy of the game used the one-time sign-in code before the hub's copy could. The fix reads the sign-in the moment Epic starts the game, so the hub closes Epic's copy in time.
4. **Epic: drill fails before the game even opens**. The drill now keeps waiting while Epic starts the game and the hub closes Epic's copy.

Steam is not changed by fixes 3 and 4.

## Install / update
Download the zip from the [latest release](../../releases/latest), unzip it, close RL Career Hub, and run **Install or update RLC Bug Fixes.bat**.

## Uninstall
Run **Uninstall RLC Bug Fixes.bat**. Every file is put back exactly as it was.

## Checking it
`%APPDATA%\rl-career-hub\hub.log` shows lines starting with `[rlc bug fixes]` when a fix does something. See README.txt for the full list.
