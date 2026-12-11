RLC BUG FIXES

Fixes for bugs in RL Career Hub 0.2.0-beta.38 that stop people from playing.
Works with any launcher or mod: the normal game, RLC Hub Addon Manager, RLCareer Overhaul, RL Career+ and others.

By r1nnit · MIT license · for RL Career Hub 0.2.0-beta.38 · manager and player careers


What it fixes

1. "Start next season" does nothing
   The hub log shows: Error occurred in handler for 'start-next-season': TypeError: Cannot read properties of undefined (reading 'mvps')
   At the end of a season the game looks for the season MVP and crashes on a player who has no season stats.
   The fix gives such a player an empty set of stats (all zeros) just before the new season starts, so the season goes on. Nothing else in your save changes.

2. Career match never starts (special letters in a pro's name or car)
   The match launcher log shows: UnicodeEncodeError: 'charmap' codec can't encode character
   The match launcher crashed when it printed a pro's name or car with a letter Windows' old text encoding can't show (like "ė").
   The fix makes it print "?" for such a letter in its log instead of crashing. Names in the game and the pros' cars are not changed.

3. Epic Games: drills never load, game stuck on "Press any button"
   On Epic, Rings, Saving and the other drills sit on the loading screen until they fail ("Training did not finish loading"), and after a career match the game is stuck on "Press any button".
   The hub starts its own copy of Rocket League with the one-time Epic sign-in code from the copy Epic starts. On some PCs Epic's copy used the code before the hub closed it, so the hub's copy was never signed in (EOS_Auth_ExchangeCodeNotFound in Rocket League's Launch.log).
   The fix reads the sign-in code from the game the moment Epic starts it, so the hub closes Epic's copy before it signs in. Steam is not affected and not changed.

4. Epic Games: drill fails before the game even opens
   On some PCs Epic takes about 3 minutes to start Rocket League. The drill gave up after 3 minutes ("Training did not finish loading"), and the game then opened on its own at the menu with nothing happening.
   The fix lets the drill keep waiting while Epic is still starting the game and while the hub closes Epic's copy (up to 6 minutes). It still gives up as before if the game never opens. Steam is not affected and not changed.
   If closing Epic's copy fails, the hub tries once more with a different Windows command, and the log says what happened.


Install
1. Download RLC-Bug-Fixes-vX.Y.Z.zip from the latest release and unzip it anywhere.
2. Close RL Career Hub (and the RLC Hub Addon Manager if you use it).
3. Double-click Install or update RLC Bug Fixes.bat.

The installer finds RL Career Hub, both the normal install and the RLC Hub Addon Manager copy if you have it, and prints which fixes it applied. If RL Career Hub is in a protected folder like Program Files, Windows asks for permission (click Yes). If RL Career Hub is somewhere else, drag its folder onto the .bat file.

What it changes:
- adds 2 files to resources\python\Lib\site-packages: rlc_bug_fixes.pth and rlc_bug_fixes_hook.py (fix 2)
- changes resources\app.asar: 2 files inside it, engine\league.js (fix 1) and setup\game-launch.js (fix 3). Only new code is added; none of the game's own code is changed or removed.
Everything is listed in %APPDATA%\RLC Bug Fixes\manifest.json, with what the uninstaller needs to put the original app.asar back exactly.

Each fix is only applied if the game code it fixes is found exactly as it is in beta 38. If the devs change or fix that code, the installer says "skipped" for that fix and leaves it alone.


Update
Close RL Career Hub, unzip the new version and run Install or update RLC Bug Fixes.bat again. It puts the original files back first, then applies the new fixes, so nothing is added twice.

After an RL Career Hub update, run it again: the update replaces the game files, so the fixes are gone until you do. Fixes the devs have fixed in the meantime are skipped.


Uninstall
Close RL Career Hub and double-click Uninstall RLC Bug Fixes.bat. It removes the 2 added files and puts the original app.asar back, byte for byte. If a game update already replaced app.asar, there is nothing of ours left in it and the uninstaller leaves it alone.


Checking it
RL Career Hub's log (%APPDATA%\rl-career-hub\hub.log) shows a line when a fix does something:
- [rlc bug fixes] next season: repaired N player stat block(s) so the season can start
- [rlc bug fixes] Epic sign-in: read the game's sign-in from its process after N s
- [rlc bug fixes] Epic: asked Epic to start Rocket League / Epic answered after N s
- [rlc bug fixes] drill: Epic is still starting Rocket League, giving it more time
- [rlc bug fixes] Epic: hub has the sign-in ... / taskkill result ... / Epic's copy is closed (or STILL OPEN - please send this)
- [rlc bug fixes] drill: <step> at N s (how long each drill step took)
- [rlc bug fixes] Epic sign-in: watching for the game Epic starts (Epic only, when a drill or match starts the game)
- [rlc bug fixes] Epic sign-in: did not get the sign-in from the game ... (please send this line if you see it)
