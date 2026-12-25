// Changes made after release 1.00 that alter how the game behaves
// (RUST/src/extras.rs). Each is a switch, off by default; the app turns them on.

nonisolated(unsafe) var RETURN_AS_SPACE = false
nonisolated(unsafe) var CAS = false
nonisolated(unsafe) var REVSPLUS_DRIFT = false
nonisolated(unsafe) var SOLID_CARS = false

/// The Revs+ bytes where its key tables differ from the Acornsoft release's.
private let CAS_TABLES: [(Int, [UInt8])] = [
    (0x39DE, [0x04, 0x84, 0x9D, 0xCF, 0xCE, 0xEE]), // configKeys+10, menuKeysSup
    (0x3DEC, [0x8C, 0x8A]),                         // shiftedKeys+10
]
private let MENU_KEYS_SUP = 0x39E0

func return_as_space() -> Bool { RETURN_AS_SPACE }
func cas() -> Bool { CAS }
func revsplus_drift() -> Bool { REVSPLUS_DRIFT }
func solid_cars() -> Bool { SOLID_CARS }

public enum Extras {
    /// Turn all the switches on or off (on for play).
    public static func set_all(_ on: Bool) {
        RETURN_AS_SPACE = on
        CAS = on
        REVSPLUS_DRIFT = on
    }

    /// Cars that cannot be driven through (SolidCars.swift). Not one of `set_all`'s: the app has it on in Hi-Res and
    /// off in Classic, which keeps the BBC's rules
    public static var solid_cars: Bool { get { SOLID_CARS } set { SOLID_CARS = newValue } }
}

/// Put in the memory changes the switches need, straight after loading the game.
func extras_apply(_ m: Mem) {
    if cas() {
        for (addr, data) in CAS_TABLES { m[addr ..< addr + data.count] = data }
    }
}

/// Where GetMenuOption finds its keys.
func menu_keys() -> Int { cas() ? MENU_KEYS_SUP : S.menuKeys }
