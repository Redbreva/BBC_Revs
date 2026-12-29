// How the sound is played.
export const rate = 48000;
export const room = 0;          // no reverb
export const volume = 1;

// ---- The original game's files. They are not on this site: the first time, the browser fetches them from where the Mac game does, with the
// player's say-so, checks them, and keeps them in its storage. The same places and marks as in Sources/RevsCore/Install.swift.
const MOXON = 'https://raw.githubusercontent.com/markmoxon/revs-source-code-bbc-micro/81ee59f5a1a4527b9fcd5ea3b2240a086216ebe4/';
const JSBEEB = 'https://raw.githubusercontent.com/mattgodbolt/jsbeeb/7bc75a1bd4225de948b9eb9ecc3462a50c9346fe/';
const FILES = [
  ['Revs2', '4-reference-binaries/acornsoft/Revs2.bin', '13b9593b0fba171095d718c2e422a5f005a844a7aeb9e8e47e27e6e2b4799cc6'],
  ['Silverstone', '4-reference-binaries/acornsoft/Silverstone.bin', '4f2ad3d23bbedd066dcc9e3a376eeb02352cdb5b2bcfd710c7097d0e66715f36'],
  ['BrandsHatch', '4-reference-binaries/revsplus/BrandsHatch.bin', '3bd1d6bc95f9bd358ded4e9711b87f0b355ebcecac6e66e1b35cb4f951ab9777'],
  ['DoningtonPark', '4-reference-binaries/revsplus/DoningtonPark.bin', 'af35d5d2237d725d3e2f48eba6548ee8779244f2b60abe02d8eba7972d6c0139'],
  ['Nurburgring', '4-reference-binaries/revsplus/Nurburgring.bin', '09f0c97123e96df5c778a3fa53a4673d0af036c14a941dcbe3a531001fe15dba'],
  ['OultonPark', '4-reference-binaries/revsplus/OultonPark.bin', 'd6eee806fb856b1742c0690dc3dcce206503192ce383b9fe0d4fd709831f883a'],
  ['Snetterton', '4-reference-binaries/revsplus/Snetterton.bin', 'd7014af604833a0dabd33e765db2c1e43ebe7af112a7d7a2e5090a83b5c86ba4'],
  ['PLUSCRN', '1-source-files/images/%24.PLUSCRN.bin', 'd3eef773a8a8deb04b83d207fe08be6fb77afd80d7da8ae62fd8ba1820eebdea'],
];
const OS_ROM = ['public/roms/os.rom', '2d9fea69017864f6962704481829f95fee08446c8c3a13826d5d4e44000ac9de'];
const TELETEXT = ['src/teletext_data.js', 'e9eeee7822ff6083f7ec19a5c62d498f9d3005eef1abde664b85fd8099a1572a'];
const MOS_FONT = '593944439d6fcef5c1dab4b0ae18d40c02667894b2e979af9b17c49121a51a6e', TELETEXT_FONT = 'c0d271eda351a0744a8c8bbd6a0832ad6a705ee755857f48f6f0b3798e3117a6';

const place = name => document.body.dataset.game + './saves/Data/' + name + '.bin';        // where the game looks for it
const have = name => { try { return localStorage.getItem(place(name)) !== null; } catch { return false; } };

async function checked(name, bytes, mark) {
  const sum = [...new Uint8Array(await crypto.subtle.digest('SHA-256', bytes))].map(b => b.toString(16).padStart(2, '0')).join('');
  if (sum !== mark) throw new Error(name + ' is not the expected file.');
  return bytes;
}
async function fetched(url, mark) {
  const name = decodeURIComponent(url.slice(url.lastIndexOf('/') + 1)), r = await fetch(url).catch(() => null);
  if (!r?.ok) throw new Error('Could not download ' + name + (r ? ': error ' + r.status : '') + '.');
  return checked(name, new Uint8Array(await r.arrayBuffer()), mark);
}
// The teletext letters are written out in jsbeeb's source as six dots to a row, each a 0 or a 1.
function teletextFont(js) {
  const from = js.indexOf('new Uint8Array(['), to = js.lastIndexOf(']);');
  const dots = js.slice(from + 16, to).split('\n').flatMap(line => line.split('//')[0].match(/\d+/g) ?? []).map(Number);
  if (from < 0 || dots.length !== 96 * 60) throw new Error('teletext_data.js is not as expected.');
  return Uint8Array.from({ length: 960 }, (_, row) => dots.slice(row * 6, row * 6 + 6).reduce((v, dot) => v << 1 | dot, 0));
}
async function install() {
  const files = await Promise.all(FILES.map(async ([name, path, mark]) => [name, await fetched(MOXON + path, mark)]));
  const [rom, js] = await Promise.all([OS_ROM, TELETEXT].map(([path, mark]) => fetched(JSBEEB + path, mark)));
  files.push(['mos_font', await checked('mos_font', rom.slice(0, 768), MOS_FONT)]);
  files.push(['teletext_font', await checked('teletext_font', teletextFont(new TextDecoder().decode(js)), TELETEXT_FONT)]);
  // As the game writes a file of its own: a mark, then a character for each byte.
  try { for (const [name, bytes] of files) localStorage.setItem(place(name), '\x01' + String.fromCharCode(...bytes)); }
  catch { throw new Error('This browser will not keep the files. A private window may not let it.'); }
}

if (![...FILES.map(f => f[0]), 'mos_font', 'teletext_font'].every(have)) {
  const note = document.getElementById('note'), box = document.createElement('div'), button = document.createElement('button'), says = document.createElement('p');
  note.hidden = true;
  note.style.display = 'none';
  box.style.cssText = 'position:fixed;inset:0;display:grid;place-content:center;justify-items:center;gap:1.2rem;padding:2rem;text-align:center;background:#060e2a;color:#fff;font:16px/1.5 system-ui,sans-serif';
  const title = document.createElement('h1');
  title.textContent = 'Revs needs the original game data';
  title.style.cssText = 'margin:0;font-size:24px';
  says.style.cssText = 'margin:0;max-width:34rem;color:#b0c0de';
  says.setAttribute('role', 'status');
  const ask = 'The Acornsoft files, the Revs+ tracks and two fonts (about 85 KB) are downloaded from Mark Moxon’s Revs source and jsbeeb on GitHub, checked, and kept in this browser. You are only asked once.';
  says.textContent = ask;
  button.textContent = 'Download';
  button.style.cssText = 'padding:.7rem 2rem;border:2px solid #fff;border-radius:10px;background:#c40e1c;color:#fff;font:600 17px system-ui,sans-serif;cursor:pointer';
  box.append(title, says, button);
  document.body.append(box);
  button.focus();
  await new Promise(done => button.addEventListener('click', async () => {
    button.disabled = true;
    says.textContent = 'Downloading the game data…';
    try { await install(); done(); } catch (e) { says.textContent = e.message + ' ' + ask; button.textContent = 'Try again'; button.disabled = false; button.focus(); }
  }));
  box.remove();
  note.hidden = false;
  note.style.display = '';
}

// ---- Keys that Revs reads and the shared page doesn't.
const KEYS = { End: 119, PageDown: 121, Delete: 117, NumpadDecimal: 65,
  Numpad0: 82, Numpad1: 83, Numpad2: 84, Numpad3: 85, Numpad4: 86, Numpad5: 87, Numpad6: 88, Numpad7: 89, Numpad8: 91, Numpad9: 92 };
const down = new Set();
for (const type of ['keydown', 'keyup']) addEventListener(type, e => {
  const game = window.webGame?.game, code = KEYS[e.code];
  if (!game || code === undefined) return;
  if (type === 'keyup') { if (down.delete(e.code)) game.game_key(code, 0, 0); return; }
  if (e.metaKey || e.ctrlKey || e.altKey) return;
  e.preventDefault();
  game.game_modifiers(e.shiftKey, false, false);
  game.game_key(code, down.has(e.code) ? 2 : 1, 0);
  down.add(e.code);
});
