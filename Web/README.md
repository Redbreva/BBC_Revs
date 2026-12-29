# Revs on the web

The Mac game, running in a browser: the BBC picture and the Hi-Res one, all six circuits, practice and competition, the racing line, the track demos with their
commentary and the race replay, with keys or a controller. The driving, screens, drawing and sound are the Mac game's own source, compiled to WebAssembly and drawn
on a 2D canvas. The download is about 18 MB, nearly all of it the Hi-Res artwork. It needs Safari 16.4 or another browser from about 2021 or later.

**The original game's files are not on the site**, for the same reason that they are not in the Mac app: they are Acornsoft's copyright. The first time, the page asks before
fetching them from the same places as the Mac app does (see [The game data](../README.md#the-game-data)), checks them against the same marks, and keeps them in the browser.

```zsh
./web.sh build                      # puts the site in ~/Developer/Builds/Revs-Web/site
./web.sh serve                      # plays it on this Mac
./web.sh test <pictures folder>     # plays it in a hidden, silent copy of Chrome
```

The tools and the page are shared by all the games and are in [BBCGameKit](https://github.com/Redbreva/BBCGameKit/tree/main/Web),
which must be cloned to `~/Developer/BBCGameKit` first. Its README says what else is needed, how to put the site on a web server, and
how the web version differs from the Mac's. The test uses the game data of the Mac app on the same Mac, and fetches nothing.

| File | What |
|---|---|
| `game.sh` | The game's name, files, lettering and port, for the shared tools, and which parts of the Mac app's files to use |
| `look.js` | How the sound is played, the keys the shared page doesn't have, and fetching the original game's files. The build stops if its marks are not those in `Install.swift` |
| `Join.swift` | Joins the game to the page: what `main.swift`'s window does on the Mac, and what the tests ask |
| `Panels.swift` | The demo's commentary and the race replay, which are windows of their own on the Mac |
| `Core.swift` | Reads the recorded demo laps, and tells the tests about the car |
| `test.mjs` | What the shared test needs to know about the game |

The game's loop runs on a thread of its own, which sleeps between frames. A page can't do that, so the build changes the program to put the loop aside while it sleeps
and pick it up again (`THREAD` in `game.sh`; BBCGameKit's README says more).

The keys are the Mac game's (see [CONTROLS.md](../CONTROLS.md)). These things are different:

- **The number keys** are the game's own, for the menus, the pits and the BBC's `Shift` and a digit. If a function key does nothing, click its button on the strip: a browser or the computer may keep it for itself, as macOS does `F11` (Show Desktop).
- **Pause:** the game also pauses on the track when the page loses the keyboard.
- **The commentary** of a demo is beside the picture where the window is wide enough, and otherwise over its right-hand side. `F7` shows the circuit you are on, or on the title screen asks which; the Mac's Game menu, which can show any, isn't there.
- **The race replay** opens from a green button at the top of the menus after a race, and fills the page. `Space` holds it, the left and right arrows skip five seconds, and `Esc` closes it.
- **Full screen** is `F10`, or `Cmd+F` on a Mac and `Ctrl+F` elsewhere.
- **The wings and settings** are kept by the browser, for this site only, with the original game's files. Clearing the site's data deletes them all, and the page asks for the files again.

`Join.swift` can also draw the pictures that the Mac's `--snapshot` saves, and run the Mac's scripted `--trace` sessions, in the browser (`test_picture` and `test_trace`).
The sessions were compared with the Mac's over 3,600 frames on each circuit and 7,200 of a competition, with the present Hi-Res view in place of the first one that `--trace` draws, and its
lettering left out. The game's memory, the sound and the BBC pictures were the same throughout, and so were the 6,331 Hi-Res pictures, but for one dot in each of two of them, by the smallest step
there is of one colour. The lettering differs only in how its edges are smoothed.
