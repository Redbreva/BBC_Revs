// What the shared browser test (BBCGameKit/Web/test.mjs) needs to know about this game.
import { readFile, readdir } from 'node:fs/promises';
import { homedir } from 'node:os';

// The page's side of it. Everything is pressed at the page's own pace, one fiftieth of a second at a time.
const R = `window.R = { g: webGame.game, s: n => webGame.game.test_state(n), go(n) { for (let i = 0; i < n; i++) webGame.step(1 / 50); },
  tap(c, shift) { if (shift) { R.g.game_modifiers(1, 0, 0); R.go(2); } R.g.game_key(c, 1, 0); R.go(5); R.g.game_key(c, 0, 0); R.go(5); if (shift) { R.g.game_modifiers(0, 0, 0); R.go(3); } },
  until(f, n) { for (let i = 0; i < n; i++) { if (f()) return true; R.go(1); } return false; },
  onTrack() { return R.s(4) === 1; },
  // Through the menus, as they come: 2 is Competition and later Start Race, then the first of everything
  menus(first) { let typed = false; for (let i = 0; i < 90 && !R.onTrack(); i++) { const q = R.s(17);
    if (first && (q === 1 || q === 4)) { R.tap(first); R.go(5); } if (q === 6 && !typed) { for (const c of [46, 21, 27, 40]) R.tap(c); typed = true; R.tap(36); } else R.tap(49); R.go(20); } },
  // On the track in Hi-Res, or in the picture there was
  track(first) { const bbc = R.s(5) !== 0; if (R.s(15)) R.tap(53); if (R.s(13)) { R.tap(98); R.go(40); } if (R.s(6)) R.tap(35); if (!R.onTrack()) { if (bbc) R.tap(111); R.menus(first); if (bbc) R.tap(111); } },
  engine() { for (let i = 0; i < 30 && !R.s(8); i++) { R.g.game_key(17, 1, 0); R.go(20); R.g.game_key(17, 0, 0); R.go(2); } } };`;
const TRACK = R + 'R.track(); R.engine();';
const F2 = "(async () => { for (const type of ['keydown', 'keyup']) { document.body.dispatchEvent(new KeyboardEvent(type, { code: 'F2', key: 'F2', bubbles: true })); await new Promise(d => setTimeout(d, 200)); } })()";

export default {
  // The player's own copy of the original game's files, as the Mac game keeps them, so that the test fetches nothing.
  async storage() {
    const dir = homedir() + '/Library/Application Support/Acornsoft Revs/Data/';
    return Promise.all((await readdir(dir)).filter(f => f.endsWith('.bin')).map(async f => ['revs./saves/Data/' + f, '\x01' + (await readFile(dir + f)).toString('latin1')]));
  },
  // x is how far the wheel has been held to the right. The mouse only works the strip and the Hi-Res menus.
  begin: TRACK, stepRight: 50, stickRight: 50, mouse: false, stickAlone: true, padKey: false, padStarts: false, padPause: false,
  hiRes: ['hiresMode', 'b:1'], titlePages: false, numberKeys: [],
  steady: TRACK, keysSteady: true,
  // Into first gear and off at the first bend, all here: the game waits for each picture to be shown, and the shared test shows none
  drawAll: true,
  rumble: TRACK + ` pad.buttons[7].value = 1; R.go(30);
    for (let i = 0; i < 8 && R.s(9) !== 1; i++) { const b = R.s(9) > 1 ? 4 : 5; pad.buttons[b].value = 1; R.go(5); pad.buttons[b].value = 0; R.go(5); } R.engine();
    for (let i = 0; i < 100 && !window.rumbles; i++) R.go(50);`,
  pause: F2, loud: TRACK, noise: [1, 115],
  // The BBC's track menu, where a click does nothing
  goHome: async ({ js }) => js(R + 'R.track(); if (R.s(5) === 0) R.tap(111); R.tap(103); R.go(60)'),
  async play({ js, key, tap, check, click, sleep, shoot, open }) {
    const is = n => js('webGame.game.test_state(' + n + ')'), run = code => js(R + '(() => { ' + code + ' })()');
    const picture = async name => { await js('window.testHold = true'); await shoot(name); await js('window.testHold = false'); };
    await js('window.testHold = true');
    // Driving
    await run('R.track(); R.engine()'); check('T starts the engine', (await is(8)) === 1);
    for (const [c, way, name] of [[37, -1, 'L'], [41, 1, ';'], [123, -1, 'the left arrow'], [124, 1, 'the right arrow']]) { const v = await run('const a = R.s(21); R.g.game_key(' + c + ', 1, 0); R.go(25); R.g.game_key(' + c + ', 0, 0); R.go(1); return R.s(21) - a'); check(name + ' steers', v * way > 0, v.toFixed(0)); }
    await run('R.g.game_key(1, 1, 0); R.go(40); R.tap(12)'); check('Q changes up', (await is(9)) === 1); await run('R.tap(48)'); check('Tab changes down', (await is(9)) === 0); await run('R.tap(12); R.g.game_key(1, 0, 0)');
    for (const [c, name] of [[1, 'S'], [126, 'the up arrow']]) { const v = await run('const a = R.s(1); R.g.game_key(' + c + ', 1, 0); R.go(120); R.g.game_key(' + c + ', 0, 0); return [a, R.s(1)]'); check(name + ' is the throttle', v[1] > v[0], v.join(' to ') + ' mph'); }
    for (const [c, name] of [[0, 'A'], [125, 'the down arrow']]) { const v = await run('R.g.game_key(1, 1, 0); R.go(60); R.g.game_key(1, 0, 0); const a = R.s(1); R.g.game_key(' + c + ', 1, 0); R.go(60); R.g.game_key(' + c + ', 0, 0); return [a, R.s(1)]'); check(name + ' brakes', v[1] < v[0], v.join(' to ') + ' mph'); }
    // The strip's keys and their other names, with a car that isn't about to crash, when the game takes no keys
    await run('R.tap(103); R.go(40); R.track(); R.engine()');
    for (const [which, name, ...ways] of [[10, 'the map', [97], [46]], [12, 'the sound', [99]], [6, 'a pause', [120], [35]], [19, 'steering help', [22, 1], [20, 1]]])
      for (const [c, shift] of which === 19 ? ways : ways.flatMap(w => [w, w])) { const v = await run('const a = R.s(' + which + '); R.tap(' + c + ', ' + !!shift + '); R.go(12); return [a, R.s(' + which + ')]'); check('key ' + c + (shift ? ' with Shift' : '') + ' changes ' + name, which === 19 ? v[1] === (c === 22 ? 1 : 0) : v[0] !== v[1], v.join(' to ')); }
    const lines = await run('return [96, 8, 15].map(c => { R.tap(c); return R.s(11); })'); check('F5, C and R change the racing line', new Set(lines).size === 3, lines.join()); await picture('racing_line');
    await run('for (let i = 0; i < 3 && R.s(11); i++) R.tap(96)');
    // The demo, with its commentary beside the picture
    await run('R.tap(98); R.until(() => R.s(13) === 1, 400); R.go(700)'); check('F7 drives a demo', (await is(13)) === 1 && (await is(1)) > 60, await is(1) + ' mph'); await picture('demo');
    const lit = async () => { const v = await is(24); return [...Array(12).keys()].filter(i => v >> i & 1).map(i => 'F' + (i + 1)).join(' '); };
    { const l = await lit(); check('in a demo PAUSE, PIT STOP and RETIRE are grey', !/F2|F4|F9/.test(l) && /F7/.test(l) && /F11/.test(l), l); }
    await click(810, 736); await run('R.go(60)'); check('Stop Demo stops it', (await is(13)) === 0);
    // And from the list of circuits, for each of them; F11 leaves it
    for (let n = 1; n <= 6; n++) { await run('if (R.s(5) !== 0) R.tap(111); if (R.s(17) !== 20) R.tap(103); R.go(40); R.tap([18, 19, 20, 21, 23, 22][' + (n - 1) + ']); R.tap(98); R.until(() => R.s(13) === 1 && R.onTrack(), 400); R.go(500)');
      check('F7 on the list: the demo of circuit ' + n, (await is(13)) === 1 && (await is(2)) === n && (await is(1)) > 60, await is(1) + ' mph'); await run('R.tap(103); R.go(40)'); check('F11 leaves it', (await is(13)) === 0 && (await is(17)) === 20); }
    await run('R.track(); R.engine(); R.tap(35); R.go(20)'); { const l = await lit(); check('paused, PIT STOP and RETIRE are grey', (await is(6)) === 1 && !/F4|F9/.test(l) && /F1 F2/.test(l), l); }
    await run('R.tap(35); R.go(20); R.engine(); R.g.game_key(1, 1, 0); R.go(40); R.tap(12); R.go(110); R.g.game_key(1, 0, 0)'); { const v = await is(1); await run('R.tap(101); R.go(20)'); check('F9 in practice goes back to the start', v > 3 && (await is(1)) === 0 && (await is(4)) === 1, v + ' mph'); }
    // Every circuit
    for (let n = 1; n <= 6; n++) { await run('if (R.s(17) !== 20) R.tap(103); R.go(40); R.tap([18, 19, 20, 21, 23, 22][' + (n - 1) + ']); R.menus()'); check('circuit ' + n, (await is(2)) === n && (await is(4)) === 1); await picture('circuit_' + n); }
    // The pits with the mouse, and the wings kept
    await run('R.tap(103); R.go(40); R.tap(23); R.tap(49); R.go(40); R.until(() => { if (R.s(17) === 7) return true; R.tap(49); R.go(10); return false; }, 20)'); const w0 = await is(16);
    await js('window.testHold = false'); await click(538, 567); await sleep(200); await js('window.testHold = true'); await run('R.tap(125); R.go(4); R.tap(20); R.tap(20)'); const w1 = await is(16); check('the wings can be set', w1 !== w0 && w1 % 100 === 33, w0 + ' to ' + w1); await picture('pits'); await run('R.menus(); R.go(20)');
    // A weekend: qualifying cut short, a race and its replay
    const race = await run('R.tap(103); R.go(50); R.tap(23); R.menus(19); const q = R.onTrack(); R.engine(); R.g.test_set(0, 0); R.go(100); R.g.test_set(0, 1); const e = R.until(() => !R.onTrack(), 5000); R.menus(19); return [q, e, R.onTrack()]');
    check('a race weekend', race.every(Boolean), race.join()); await run('R.engine(); R.g.game_key(1, 1, 0); R.go(750); R.tap(12); R.go(110); R.g.game_key(1, 0, 0)'); check('driving in the race', (await is(1)) > 20, await is(1) + ' mph'); await picture('race');
    await run('R.tap(101); R.go(60)'); { const l = await lit(); check('and then PAUSE, PIT STOP and RETIRE are grey', !/F2|F4|F9/.test(l) && /F11/.test(l), l); }
    let waited = 0; while (waited < 12000 && !(await run('return R.until(() => !R.onTrack(), 500)'))) waited += 500; await run('R.go(60)'); check('F9 retires', (await is(4)) !== 1, 'after ' + waited / 50 + ' s of the race'); check('and the race can be watched', (await is(14)) === 1); await picture('points');
    await click(900, 17); check('from its button', (await is(15)) === 1); await run('R.go(150)'); await picture('replay'); const t = await is(22); check('which plays', t > 2, t.toFixed(1) + ' s');
    await run('R.tap(49)'); const t1 = await is(22); await run('R.go(20)'); check('Space holds it', (await is(22)) === t1); await run('R.tap(124)'); check('the right arrow skips ahead', (await is(22)) > t1 + 4); await run('R.tap(53)'); check('Escape closes it', (await is(15)) === 0);
    // F7 on the title screen asks which demo
    for (const how of ['Space', 'a click', 'F1']) { await open(); await js(R); await run('R.go(20); if (R.s(5) !== 0) R.tap(111); R.go(10)'); const title = await is(17); await run('R.tap(98); R.go(100)');
      check('F7 on the title screen shows the circuits', title === 0 && (await is(13)) === 0 && (await is(17)) === 20); if (how === 'Space') await picture('choose_demo');
      if (how === 'a click') { await js('window.testHold = false'); for (const y of [265, 265]) { await click(300, y); await sleep(300); } await js('window.testHold = true'); } else await run('R.tap(19); R.go(5); R.tap(' + (how === 'F1' ? 122 : 49) + ')');
      await run('R.go(300)'); const d = await is(13), c = await is(2); check(how + (how === 'F1' ? ' races instead' : ' plays the demo of the one chosen'), c === 2 && d === (how === 'F1' ? 0 : 1), 'circuit ' + c + ', demo ' + d); }
    // Kept
    await js("webGame.game.game_key(103, 1, 0)"); await run('R.go(10); R.g.game_key(103, 0, 0)'); await open(); await run('R.go(20); R.menus()'); check('the wings are there after a reload', (await is(16)) === w1, String(await is(16)));
    check('Command and F belong to the game', (await js("(() => { const f = document.documentElement.requestFullscreen; let n = 0; document.documentElement.requestFullscreen = async () => { n++; }; const e = new KeyboardEvent('keydown', { code: 'KeyF', key: 'f', metaKey: true, bubbles: true, cancelable: true }); document.body.dispatchEvent(e); document.documentElement.requestFullscreen = f; return e.defaultPrevented && n === 1; })()")));
    // The rumble: every tyre slip, bump and stretch of grass in half a minute of full throttle with no steering
    await js(`window.felt = []; window.pad = { index: 0, connected: true, mapping: 'standard', id: 'Test', axes: [0,0,0,0], buttons: Array.from({ length: 17 }, () => ({ value: 0 })),
      vibrationActuator: { playEffect: async (kind, e) => { felt.push([kind, Math.round(e.duration)]); } } }; navigator.getGamepads = () => [window.pad]`);
    await run('R.go(10); R.track(); R.engine()'); check('a controller chooses JOYSTICK', (await is(18)) === 1);
    const ride = await run(`const out = []; pad.buttons[7].value = 1; R.go(30); pad.buttons[5].value = 1; R.go(5); pad.buttons[5].value = 0;
      for (let i = 0; i < 2500; i++) { const n = felt.length; R.go(1); out.push([R.s(25), R.s(26), felt.length - n, felt.length > n ? felt.at(-1)[1] : 0]); } pad.buttons[7].value = 0; return out;`);
    const hum = ride.filter(r => r[0] > 0), knocks = ride.at(-1)[1] - ride[0][1]; check('the grass and the tyres are felt', hum.length > 50 && hum.some(r => r[0] > 0.4), hum.length + ' frames, up to ' + Math.max(...ride.map(r => r[0])).toFixed(2));
    check('and knocks', knocks > 0 && ride.some(r => r[3] > 170 && r[3] !== 250), String(knocks));
    { let left = 0, gaps = 0; for (const r of ride) { left = Math.max(left - 20, r[2] ? r[3] : 0); if (r[0] > 0 && left <= 0) gaps++; } check('with no gaps in the steady rumble', gaps === 0, String(gaps)); }
    const quiet = await run('R.track(); R.engine(); if (!R.s(6)) R.tap(35); R.go(20); const p = R.s(6); felt.length = 0; R.go(200); const n = felt.length; R.tap(35); return [p, n]'); check('nothing is felt while it is paused', quiet[0] === 1 && quiet[1] === 0, quiet.join());
    await js('navigator.getGamepads = () => []'); await run('R.go(30); if (R.s(6)) R.tap(35); R.go(10)');
    await run('R.track(); R.engine()'); await js('window.testHold = false');
  },
  // Every frame of the forty minutes: driving, badly, on all the circuits, in races and in demos, with the keys and the controller by turns.
  keepGoing: `if (i === 0) navigator.getGamepads = () => [window.pad]; if (i % 3600 === 0) press(100);
    pad.buttons[7].value = i % 700 < 640 ? 1 : 0; pad.axes[0] = i % 400 < 60 ? 0.5 : 0; pad.buttons[5].value = i % 200 < 10 && g.test_state(9) < 1 ? 1 : 0;
    if (i % 3600 === 0) { ${R} const n = i / 3600; if (R.s(13)) { R.tap(98); R.go(40); } if (R.s(17) !== 20) { R.tap(103); R.go(40); }
      R.tap([18, 19, 20, 21, 23, 22][n % 6]); R.menus(n % 3 === 1 ? 19 : 0); if (n % 5 === 4) R.tap(98); else { R.engine(); g.game_key(1, 1, 0); R.go(40); R.tap(12); } soak.games++; }
    if (i % 700 === 0) { g.game_key(1, 1, 0); } if (i % 700 === 640) g.game_key(1, 0, 0);
    if (i % 400 === 200) press(12); if (i % 900 === 800) press(48);
    if (i % 500 === 100) press([97, 96, 46, 99, 96][i / 500 % 5 | 0]);
    if (i % 300 === 290 && !g.test_state(8)) R.engine();
    if (i % 3600 === 2400 && i / 3600 % 3 > 1) g.test_set(0, 1);`,
};
