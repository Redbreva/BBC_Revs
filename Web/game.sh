# What BBCGameKit/Web/web.sh needs to know about this game.
NAME=Revs
KIND=painted                              # it paints its window with Core Graphics; the views of the track it draws a pixel at a time
THREAD=yes                                # its loop has a thread of its own, and sleeps between frames
SIMD=yes
FETCHES=https://raw.githubusercontent.com # where look.js gets the original game's files, as the Mac game does
APP_FILES=(Game HiResMenu MenuScreens Strip Keys Devices)
FONTS=(Menlo-Bold 'MonospacedSystem-Bold:·●—' 'Arial-BoldItalicMT:Ü·' 'Arial-BoldMT:·×—–…üÜ' 'HelveticaNeue:—–→×·…üÜ')
GLYPHS=('HelveticaNeue-Bold:10.5,11.5:—' 'HelveticaNeue-Medium:11.5:▲▼' MonospacedDigitSystem-Bold:19)
PORT=8148                                 # where ./web.sh serve puts it on this Mac
art=Sources/RevsCore/Resources
PICTURES=() FILES=()
for f in "$GAME/$art"/*.jpg; do PICTURES+=("$art/${f:t}=${f:t}"); done
# The first cockpit is only for the tests, and the self-driver's lines only for the trace.
for f in "$GAME/$art"/*.(png|json) "$GAME/$art"/Demos/*.json; do
  [[ ${f:t} == (dash_*|wheel).png ]] || FILES+=("$art/${f#$GAME/$art/}=${f#$GAME/$art/}")
done
take() {
  local core="$TO/RevsCore"
  # look.js checks the original files by the same marks as the Mac game.
  for mark in $(grep -oE "'[0-9a-f]{64}'" "$WEB/look.js" | tr -d "'"); do
    grep -q "$mark" "$GAME/Sources/RevsCore/Install.swift" || { echo "look.js has a mark that Install.swift hasn't: $mark" >&2; exit 1; }
  done
  rm "$core"/{Install,TrackSurvey}.swift              # look.js does the first; the other writes pictures to files on a Mac
  sed -i '' 's/Foundation\.\([a-z]\)/WASILibc.\1/g' "$core"/*.swift
  # The files are where the page has put them.
  perl -0pi -e 's/\/\/\/ The core.s resource bundle:.*?\n\}\(\)\n//s; s/guard let url = resourceBundle.*?else \{ fatal/guard let d = try? Data(contentsOf: resource("\$\{\}", name + "." + ext)) else { fatal/s; s/resource\("\$\{\}", (.*?)\)\) else/resource($1)) else/;
    s/(func resourceData)/func resource(_ file: String) -> URL { URL(fileURLWithPath: "\/bundle\/" + file) }\n\n$1/' "$core/TrackMap.swift"
  perl -0pi -e 's/public static var userDataDir: URL \{.*?\n    \}/public static var userDataDir: URL { URL(fileURLWithPath: "\/saves\/Data") }/s; s/        var dirs: .*?dirs\.append\(userDataDir\)\n        return dirs/        return [userDataDir]/s' "$core/GameData.swift"
  # A demo has tens of thousands of small numbers, which JSONDecoder's stand-in does not read.
  perl -0pi -e 's/(public static func load\(track: Track\) -> DemoRecording\? \{).*?\n    \}\n/$1 webDemo("\\(track)") }\n/s; s/    public static func load\(from path.*?\n    \}\n//s;
    s/(private static func formatRPM\(_ rpm: Int\) -> String \{).*?\n    \}\n/$1 rpm.formatted() }\n/s; s/: Codable \{/ {/g' "$core/DemoPlayer.swift"
  perl -0pi -e 's/(private let valueFont: CTFont = )\{.*?\n    \}\(\)/$1CTFontCreateWithName("MonospacedDigitSystem-Bold", 19, nil)/s;
    s/attrs as \[NSAttributedString\.Key: Any\]/Dictionary(uniqueKeysWithValues: attrs.map { (NSAttributedString.Key(\$0.key), \$0.value) })/g' "$core/HiResHUD.swift"
  perl -0pi -e 's/        dash_base = RgbaImage\.resource.*?wheel_square = [^\n]*\n/        let none = RgbaImage(w: 1, h: 1, px: [0, 0, 0, 0])\n        (dash_base, dash_glass, dash_lamp, wheel_square) = (none, none, none, none)\n/s' "$core/HiRes.swift"
  # Int has 32 bits on the web, and a clock that counts two million cycles a second soon needs more.
  perl -pi -e 's/UInt64\(Swift\.max\(0, Int\(snap\.start_cycle\) \+ \((.*?)\) \* Int\(CYCLES_PER_LINE\)\)\)/UInt64(Swift.max(0, Int64(snap.start_cycle) + Int64($1) * Int64(CYCLES_PER_LINE)))/' "$core/Video.swift"
  # The trace proves the drawing that the game uses now, but for the lettering, which is not quite the Mac's.
  perl -0pi -e 's/    public static func run\(.*?\n    \}\n//s; s/HiResRenderer\(first_art: true\)/HiResRenderer(lettering: false)/' "$core/Trace.swift"
  perl -pi -e 's/init\(first_art: Bool = false\)/init(first_art: Bool = false, lettering: Bool = true)/; s/hud = first_art \?/hud = first_art || !lettering ?/' "$core/HiRes.swift"
  cp "$WEB/Core.swift" "$core/Web.swift"
  # The game's loop. What it keeps between runs goes in the browser's storage, and working out the rest of qualifying lets the page draw.
  perl -0pi -e 's/    private static let wingsKey.*?(?=    private let framePeriod)//s; s/            DispatchQueue\.main\.async \{ NSApp\.terminate\(nil\) \}\n//;
    s/if d > 0 \{ Thread\.sleep\(forTimeInterval: d\) \}/Thread.sleep(forTimeInterval: d)/; s/if next_tick > now \{ (Thread\.sleep\(forTimeInterval: next_tick - now\)) \}/$1/;
    s/(    let menu = HiResMenu\(\)\n)/$1    \/\/\/ At the track menu, and not the title\n    private(set) var atTracks = false\n/; s/(        \/\/ 2\. The mode 7 track menu)/        atTracks = true\n$1/; s/(    private func play\([^\n]*\n)/$1        atTracks = false\n/;
    s/(if fastFinishingQualy \{\n)/$1                Thread.sleep(forTimeInterval: 0)\n/; s/                if let p = shared\.with\(\{ let x = shared\.demoRequestPath.*?\} else if let t/                if let t/s;
    s/            if let p = reqDemoPath.*?\n            \}\n//s' "$APP/Game.swift"
  perl -0pi -e 's/guard let src = CGImageSourceCreateWithData.*?let p = ctx\.makeImage\(\)!/let p = webPicture(name)/s'  "$APP/MenuScreens.swift"
  # The parts of main.swift that are not tied to a Mac window: where things go in it, the controller, the banners and the frame loop.
  { echo 'import AppleShims'; echo 'import BBCController'; echo 'import RevsCore'
    web "$FROM/main.swift" | perl -0ne '
      sub part { my ($p) = @_; die "main.swift has changed: $p" unless /$p/s; return $1 }
      print "enum GameView {\n", part(qr{(    /// The standard 1024 x 832 frame fitted.*?)\n    override func draw}s), "}\n", part(qr{(/// 0x00RRGGBB pixels as an image.*?\n\}\n)}s), "final class AppDelegate: Player {\n",
        part(qr{(    /// F8, on any screen.*?\n    \}\n)}s) =~ s/private //r, part(qr{(    func tick\(.*?\n    \}\n)}s), part(qr{(    func drawControllerPill.*?\n    \}\n)}s), "}\n"' \
      | perl -0pe 's/tick\(_ link: CADisplayLink\)/tick(_ now: Double)/; s/link\.timestamp/now/g; s/\n[^\n]*(replayMenuItem|lineMenuItems|lineSubmenuItem|stopDemoItem|demoPanel\?\.position)[^\n]*//g'; } > "$APP/Window.swift"
  cp "$WEB/Panels.swift" "$APP/"
  # The scripts of moments that the Mac's --snapshot saves, for the tests.
  { echo 'import AppleShims'; echo 'import BBCFrame'; echo 'import RevsCore'
    web "$FROM/Snapshot.swift" | sed '1,/^enum Snapshot/d' | perl -0pe 's/^/enum Snapshot {\n    static func framed(_ i: CGImage, menu: CGImage? = nil, _ s: StripLook) -> (CGImage, CGImage?, StripLook) { (i, menu, s) }\n    static func write(_ f: (CGImage, CGImage?, StripLook), _ u: URL) { webShots.append((u.lastPathComponent, f.0, f.1, f.2)) }\n\n/; s/    static func write\(_ img.*?(?=    \/\/\/ The window.s frame buffer)//s; s/    \/\/\/ One session from frame.*?(?=    \/\/\/ The gallery)//s;
      s/    static func contact\(.*?(?=    \/\/ MARK: The Hi-Res menus)//s; s/    \/\/ MARK: The window.s own loop.*/}\n/s'; } > "$APP/Snapshot.swift"
}
