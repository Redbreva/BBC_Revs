// A small exact PNG decoder for the Hi-Res artwork (8-bit RGB or RGBA, not
// interlaced): the bytes as stored, with no colour management, so the
// pixels are the same as the Rust version's `png` crate gave.

import Compression
import Foundation

struct RgbaImage {
    var w: Int
    var h: Int
    var px: [UInt8] // RGBA, 4 bytes a pixel

    static func fromPNG(_ data: [UInt8]) -> RgbaImage {
        func be32(_ i: Int) -> Int { Int(data[i]) << 24 | Int(data[i + 1]) << 16 | Int(data[i + 2]) << 8 | Int(data[i + 3]) }
        precondition(Array(data[0 ..< 8]) == [137, 80, 78, 71, 13, 10, 26, 10], "not a PNG")
        var i = 8
        var w = 0, h = 0, ctype = 0
        var idat: [UInt8] = []
        while i + 8 <= data.count {
            let n = be32(i)
            let type = String(bytes: data[i + 4 ..< i + 8], encoding: .ascii) ?? ""
            let body = i + 8
            if type == "IHDR" {
                w = be32(body)
                h = be32(body + 4)
                precondition(data[body + 8] == 8 && data[body + 12] == 0, "only 8-bit, non-interlaced PNGs")
                ctype = Int(data[body + 9])
            } else if type == "IDAT" {
                idat.append(contentsOf: data[body ..< body + n])
            } else if type == "IEND" {
                break
            }
            i = body + n + 4
        }
        let bpp = ctype == 6 ? 4 : ctype == 2 ? 3 : 0
        precondition(bpp != 0, "unsupported PNG colour type \(ctype)")
        let stride = w * bpp
        let rawSize = h * (stride + 1)
        var raw = [UInt8](repeating: 0, count: rawSize)
        // zlib stream: skip the 2-byte header; Compression's ZLIB is raw DEFLATE
        let got = idat.withUnsafeBufferPointer { src in
            raw.withUnsafeMutableBufferPointer { dst in
                compression_decode_buffer(dst.baseAddress!, rawSize, src.baseAddress! + 2, src.count - 2, nil, COMPRESSION_ZLIB)
            }
        }
        precondition(got == rawSize, "PNG data inflated to \(got) of \(rawSize) bytes")
        var out = [UInt8](repeating: 0, count: h * stride)
        var prev = [UInt8](repeating: 0, count: stride)
        for y in 0 ..< h {
            let f = raw[y * (stride + 1)]
            var line = Array(raw[y * (stride + 1) + 1 ..< (y + 1) * (stride + 1)])
            for x in 0 ..< stride {
                let a = x >= bpp ? Int(line[x - bpp]) : 0
                let b = Int(prev[x])
                let c = x >= bpp ? Int(prev[x - bpp]) : 0
                let pred: Int
                switch f {
                case 0: pred = 0
                case 1: pred = a
                case 2: pred = b
                case 3: pred = (a + b) / 2
                case 4:
                    let p = a + b - c
                    let pa = abs(p - a), pb = abs(p - b), pc = abs(p - c)
                    pred = pa <= pb && pa <= pc ? a : pb <= pc ? b : c
                default: fatalError("bad PNG filter \(f)")
                }
                line[x] = line[x] &+ UInt8(truncatingIfNeeded: pred)
            }
            out.replaceSubrange(y * stride ..< (y + 1) * stride, with: line)
            prev = line
        }
        if bpp == 4 { return RgbaImage(w: w, h: h, px: out) }
        var rgba = [UInt8](repeating: 255, count: w * h * 4)
        for p in 0 ..< w * h {
            rgba[p * 4] = out[p * 3]
            rgba[p * 4 + 1] = out[p * 3 + 1]
            rgba[p * 4 + 2] = out[p * 3 + 2]
        }
        return RgbaImage(w: w, h: h, px: rgba)
    }

    static func resource(_ name: String) -> RgbaImage {
        guard let url = Bundle.module.url(forResource: name, withExtension: "png", subdirectory: "Resources"),
              let d = try? Data(contentsOf: url) else { fatalError("missing resource \(name).png") }
        return fromPNG([UInt8](d))
    }

    func scaled_bilinear(_ dst_w: Int, _ dst_h: Int) -> RgbaImage {
        var out = [UInt8](repeating: 0, count: dst_w * dst_h * 4)
        let sx_scale = Double(w) / Double(Swift.max(dst_w, 1))
        let sy_scale = Double(h) / Double(Swift.max(dst_h, 1))
        for y in 0 ..< dst_h {
            let fy = (Double(y) + 0.5) * sy_scale - 0.5
            let y0 = as_isize(fy.floor()).clamp(0, h - 1)
            let y1 = Swift.min(y0 + 1, h - 1)
            let ty = (fy - Double(y0)).clamp(0.0, 1.0)
            for x in 0 ..< dst_w {
                let fx = (Double(x) + 0.5) * sx_scale - 0.5
                let x0 = as_isize(fx.floor()).clamp(0, w - 1)
                let x1 = Swift.min(x0 + 1, w - 1)
                let tx = (fx - Double(x0)).clamp(0.0, 1.0)
                let i00 = (y0 * w + x0) * 4, i10 = (y0 * w + x1) * 4
                let i01 = (y1 * w + x0) * 4, i11 = (y1 * w + x1) * 4
                for ch in 0 ..< 4 {
                    let a = Double(px[i00 + ch]) * (1.0 - tx) + Double(px[i10 + ch]) * tx
                    let b = Double(px[i01 + ch]) * (1.0 - tx) + Double(px[i11 + ch]) * tx
                    out[(y * dst_w + x) * 4 + ch] = as_u8((a * (1.0 - ty) + b * ty).round().clamp(0.0, 255.0))
                }
            }
        }
        return RgbaImage(w: dst_w, h: dst_h, px: out)
    }
}
