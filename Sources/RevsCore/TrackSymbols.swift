// Label addresses in each extra track file (generated from RUST/src/track_symbols.rs).

public enum Track: Int, CaseIterable, Sendable {
    case Silverstone, BrandsHatch, DoningtonPark, OultonPark, Snetterton, Nurburgring
}

struct TrackSyms {
    let yawAngleLo: Int
    let yawAngleHi: Int
    let segmentSlope: Int
    let xTrackCurve: Int
    let zTrackCurve: Int
    let subSection: Int
    let subSectionSegment: Int
    let trackSubSize: Int
    let trackSubCount: Int
    let trackYawDeltaLo: Int
    let trackYawDeltaHi: Int
    let trackSlopeDelta: Int
    let trackYawAngleLo: Int
    let trackYawAngleHi: Int
    let trackSlope: Int
    let trackSubConfig: Int
    let modifyAddressLo: Int
    let modifyAddressHi: Int
    let newContentLo: Int
    let newContentHi: Int
    let Multiply8x8Signed: Int
    let CalcSegmentVector: Int
    let UpdateDataPointers: Int
    let MoveToNextVector: Int
    let SetSegmentVector: Int
    let HookSectionFrom: Int
    let HookFirstSegment: Int
    let HookDataPointers: Int
    let HookSegmentVector: Int
    let HookMoveBack: Int
    let HookForward: Int
    let HookFlipAbsolute: Int
    let Hook80Percent: Int
    let HookSlopeJump: Int
    let HookBackground: Int
    let HookFixHorizon: Int
    let HookUpdateHorizon: Int
    let HookFieldOfView: Int
    let HookFlattenHills: Int
    let HookJoystick: Int
    let ModifyGameCode: Int
}

let BRANDSHATCH_SYMS = TrackSyms(
    yawAngleLo: 0x53FA,
    yawAngleHi: 0x53FB,
    segmentSlope: 0x53FC,
    xTrackCurve: 0x57BF,
    zTrackCurve: 0x58BF,
    subSection: 0x53F8,
    subSectionSegment: 0x53FD,
    trackSubSize: 0x5728,
    trackSubCount: 0x53F9,
    trackYawDeltaLo: 0x5528,
    trackYawDeltaHi: 0x5428,
    trackSlopeDelta: 0x5628,
    trackYawAngleLo: 0x5846,
    trackYawAngleHi: 0x5864,
    trackSlope: 0x5828,
    trackSubConfig: 0x5882,
    modifyAddressLo: 0x5400,
    modifyAddressHi: 0x5414,
    newContentLo: 0x5500,
    newContentHi: 0x5514,
    Multiply8x8Signed: 0x57BB,
    CalcSegmentVector: 0x5472,
    UpdateDataPointers: 0x5582,
    MoveToNextVector: 0x557F,
    SetSegmentVector: 0x55C4,
    HookSectionFrom: 0x5672,
    HookFirstSegment: 0x5A1B,
    HookDataPointers: 0x54F1,
    HookSegmentVector: 0x5572,
    HookMoveBack: 0x55BD,
    HookForward: 0x0000,
    HookFlipAbsolute: 0x54EB,
    Hook80Percent: 0x53F0,
    HookSlopeJump: 0x59E9,
    HookBackground: 0x0000,
    HookFixHorizon: 0x5772,
    HookUpdateHorizon: 0x56AF,
    HookFieldOfView: 0x56BC,
    HookFlattenHills: 0x56C8,
    HookJoystick: 0x57A1,
    ModifyGameCode: 0x5700)

let DONINGTONPARK_SYMS = TrackSyms(
    yawAngleLo: 0x53FC,
    yawAngleHi: 0x53FD,
    segmentSlope: 0x53FE,
    xTrackCurve: 0x57BF,
    zTrackCurve: 0x58BF,
    subSection: 0x53FA,
    subSectionSegment: 0x53FF,
    trackSubSize: 0x5728,
    trackSubCount: 0x53FB,
    trackYawDeltaLo: 0x5528,
    trackYawDeltaHi: 0x5428,
    trackSlopeDelta: 0x5628,
    trackYawAngleLo: 0x5846,
    trackYawAngleHi: 0x5864,
    trackSlope: 0x5828,
    trackSubConfig: 0x5882,
    modifyAddressLo: 0x5400,
    modifyAddressHi: 0x5414,
    newContentLo: 0x5500,
    newContentHi: 0x5514,
    Multiply8x8Signed: 0x54EB,
    CalcSegmentVector: 0x5472,
    UpdateDataPointers: 0x5582,
    MoveToNextVector: 0x557F,
    SetSegmentVector: 0x55C4,
    HookSectionFrom: 0x5672,
    HookFirstSegment: 0x5A1B,
    HookDataPointers: 0x54EF,
    HookSegmentVector: 0x5572,
    HookMoveBack: 0x55BD,
    HookForward: 0x53E9,
    HookFlipAbsolute: 0x53D7,
    Hook80Percent: 0x57B6,
    HookSlopeJump: 0x59C9,
    HookBackground: 0x59ED,
    HookFixHorizon: 0x5772,
    HookUpdateHorizon: 0x56AF,
    HookFieldOfView: 0x56BC,
    HookFlattenHills: 0x56C8,
    HookJoystick: 0x5779,
    ModifyGameCode: 0x5700)

let OULTONPARK_SYMS = TrackSyms(
    yawAngleLo: 0x53FA,
    yawAngleHi: 0x53FB,
    segmentSlope: 0x53FC,
    xTrackCurve: 0x57BF,
    zTrackCurve: 0x58BF,
    subSection: 0x53F8,
    subSectionSegment: 0x53FD,
    trackSubSize: 0x5728,
    trackSubCount: 0x53F9,
    trackYawDeltaLo: 0x5528,
    trackYawDeltaHi: 0x5428,
    trackSlopeDelta: 0x5628,
    trackYawAngleLo: 0x5846,
    trackYawAngleHi: 0x5864,
    trackSlope: 0x5828,
    trackSubConfig: 0x5882,
    modifyAddressLo: 0x5400,
    modifyAddressHi: 0x5414,
    newContentLo: 0x5500,
    newContentHi: 0x5514,
    Multiply8x8Signed: 0x54EB,
    CalcSegmentVector: 0x5472,
    UpdateDataPointers: 0x5582,
    MoveToNextVector: 0x557F,
    SetSegmentVector: 0x55C4,
    HookSectionFrom: 0x5672,
    HookFirstSegment: 0x5A1B,
    HookDataPointers: 0x54EF,
    HookSegmentVector: 0x5572,
    HookMoveBack: 0x55BD,
    HookForward: 0x0000,
    HookFlipAbsolute: 0x59E1,
    Hook80Percent: 0x53E8,
    HookSlopeJump: 0x59E7,
    HookBackground: 0x0000,
    HookFixHorizon: 0x5772,
    HookUpdateHorizon: 0x56AF,
    HookFieldOfView: 0x56BC,
    HookFlattenHills: 0x56C8,
    HookJoystick: 0x57A1,
    ModifyGameCode: 0x5700)

let SNETTERTON_SYMS = TrackSyms(
    yawAngleLo: 0x53FA,
    yawAngleHi: 0x53FB,
    segmentSlope: 0x53FC,
    xTrackCurve: 0x57BF,
    zTrackCurve: 0x58BF,
    subSection: 0x53F8,
    subSectionSegment: 0x53FD,
    trackSubSize: 0x5728,
    trackSubCount: 0x53F9,
    trackYawDeltaLo: 0x5528,
    trackYawDeltaHi: 0x5428,
    trackSlopeDelta: 0x5628,
    trackYawAngleLo: 0x5846,
    trackYawAngleHi: 0x5864,
    trackSlope: 0x5828,
    trackSubConfig: 0x5882,
    modifyAddressLo: 0x5400,
    modifyAddressHi: 0x5414,
    newContentLo: 0x5500,
    newContentHi: 0x5514,
    Multiply8x8Signed: 0x54EB,
    CalcSegmentVector: 0x5472,
    UpdateDataPointers: 0x5582,
    MoveToNextVector: 0x557F,
    SetSegmentVector: 0x55C4,
    HookSectionFrom: 0x5672,
    HookFirstSegment: 0x5A1B,
    HookDataPointers: 0x54EF,
    HookSegmentVector: 0x5572,
    HookMoveBack: 0x55BD,
    HookForward: 0x0000,
    HookFlipAbsolute: 0x59C1,
    Hook80Percent: 0x53C8,
    HookSlopeJump: 0x59C7,
    HookBackground: 0x59E8,
    HookFixHorizon: 0x5772,
    HookUpdateHorizon: 0x56AF,
    HookFieldOfView: 0x56BC,
    HookFlattenHills: 0x56C8,
    HookJoystick: 0x57A1,
    ModifyGameCode: 0x5700)

let NURBURGRING_SYMS = TrackSyms(
    yawAngleLo: 0x53FC,
    yawAngleHi: 0x53FD,
    segmentSlope: 0x53FE,
    xTrackCurve: 0x57BF,
    zTrackCurve: 0x58BF,
    subSection: 0x53FA,
    subSectionSegment: 0x53FF,
    trackSubSize: 0x5728,
    trackSubCount: 0x53FB,
    trackYawDeltaLo: 0x5528,
    trackYawDeltaHi: 0x5428,
    trackSlopeDelta: 0x5628,
    trackYawAngleLo: 0x5846,
    trackYawAngleHi: 0x5864,
    trackSlope: 0x5828,
    trackSubConfig: 0x5882,
    modifyAddressLo: 0x5400,
    modifyAddressHi: 0x5414,
    newContentLo: 0x5500,
    newContentHi: 0x5514,
    Multiply8x8Signed: 0x555C,
    CalcSegmentVector: 0x5472,
    UpdateDataPointers: 0x5582,
    MoveToNextVector: 0x557F,
    SetSegmentVector: 0x55BD,
    HookSectionFrom: 0x5672,
    HookFirstSegment: 0x5A1B,
    HookDataPointers: 0x54EB,
    HookSegmentVector: 0x5572,
    HookMoveBack: 0x53F3,
    HookForward: 0x0000,
    HookFlipAbsolute: 0x54FA,
    Hook80Percent: 0x5555,
    HookSlopeJump: 0x57AD,
    HookBackground: 0x0000,
    HookFixHorizon: 0x5772,
    HookUpdateHorizon: 0x5755,
    HookFieldOfView: 0x5456,
    HookFlattenHills: 0x56C4,
    HookJoystick: 0x59D9,
    ModifyGameCode: 0x5700)

func track_syms(_ track: Track) -> TrackSyms {
    switch track {
    case .BrandsHatch: return BRANDSHATCH_SYMS
    case .DoningtonPark: return DONINGTONPARK_SYMS
    case .OultonPark: return OULTONPARK_SYMS
    case .Snetterton: return SNETTERTON_SYMS
    case .Nurburgring: return NURBURGRING_SYMS
    case .Silverstone: fatalError("Silverstone has no extra track symbols")
    }
}
