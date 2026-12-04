import AppKit

/// The app icon (`RevsApp --icon <file.png>`): the Rust app's 512x512 icon,
/// pixel for pixel (sky, grass, a road with kerbs, the REVS colour bar).
enum Icon {
    static func pixels() -> [UInt8] {
        let W = 512, H = 512
        var out = [UInt8](repeating: 0, count: W * H * 4)
        for y in 0 ..< H {
            for x in 0 ..< W {
                let dx = max(0, 96 - x, x - (W - 1 - 96))
                let dy = max(0, 96 - y, y - (H - 1 - 96))
                if dx * dx + dy * dy > 96 * 96 { continue }
                var r: Int, g: Int, b: Int
                if y < 270 {
                    let t = Double(y) / 270.0
                    r = Int(10 + 25 * t); g = Int(35 + 75 * t); b = Int(150 + 95 * t)
                } else if y < 292 {
                    (r, g, b) = (0, 210, 0)
                } else {
                    let t = Double(y - 292) / Double(H - 292)
                    let half_w = 18 + t * 210
                    let cx = abs(Double(x) - Double(W) / 2)
                    if cx < half_w {
                        if abs(cx - half_w) < 10 + t * 14 {
                            let stripe = Int(Double(y) / (10 + 18 * t)) % 2
                            (r, g, b) = stripe == 0 ? (235, 30, 30) : (245, 245, 245)
                        } else if cx < 3 + t * 5 && Int(Double(y) / (14 + 16 * t)) % 2 == 0 {
                            (r, g, b) = (245, 245, 245)
                        } else {
                            (r, g, b) = (28, 30, 36)
                        }
                    } else {
                        (r, g, b) = (0, 175, 0)
                    }
                }
                if 54 <= y && y < 74 && 64 <= x && x < W - 64 {
                    if x < 200 { (r, g, b) = (245, 40, 40) } else if x < 312 { (r, g, b) = (250, 215, 20) } else { (r, g, b) = (20, 220, 245) }
                }
                if x < 16 || x >= W - 16 || y < 16 || y >= H - 16 || dx * dx + dy * dy > 84 * 84 {
                    r = Int(Double(r) * 0.7 + 40); g = Int(Double(g) * 0.7 + 40); b = Int(Double(b) * 0.7 + 50)
                }
                let i = (y * W + x) * 4
                out[i] = UInt8(r); out[i + 1] = UInt8(g); out[i + 2] = UInt8(b); out[i + 3] = 255
            }
        }
        return out
    }

    static func write(to path: String) {
        var px = pixels()
        let rep = px.withUnsafeMutableBufferPointer { p -> NSBitmapImageRep in
            var planes: UnsafeMutablePointer<UInt8>? = p.baseAddress
            let r = NSBitmapImageRep(bitmapDataPlanes: &planes, pixelsWide: 512, pixelsHigh: 512, bitsPerSample: 8, samplesPerPixel: 4,
                                     hasAlpha: true, isPlanar: false, colorSpaceName: .deviceRGB, bytesPerRow: 512 * 4, bitsPerPixel: 32)!
            return r.copy() as! NSBitmapImageRep
        }
        try! rep.representation(using: .png, properties: [:])!.write(to: URL(fileURLWithPath: path))
    }
}
