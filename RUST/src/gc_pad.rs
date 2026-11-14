//! The Mac's own Game Controller framework (GCController), read through the
//! Objective-C runtime. gilrs reads controllers as raw HID devices, which
//! works over USB, but a DualSense paired over Bluetooth sends gilrs
//! nothing (measured: connected, no events at all); macOS itself drives
//! the Bluetooth PlayStation and Xbox controllers and hands them to apps
//! through this framework. It needs no crate: the framework and the
//! Objective-C runtime are part of every Mac.

#![cfg(target_os = "macos")]

use std::ffi::{c_void, CStr};

type Id = *mut c_void;

#[link(name = "objc")]
extern "C" {
    fn objc_getClass(name: *const std::ffi::c_char) -> Id;
    fn sel_registerName(name: *const std::ffi::c_char) -> Id;
    fn objc_msgSend();
    fn objc_autoreleasePoolPush() -> *mut c_void;
    fn objc_autoreleasePoolPop(pool: *mut c_void);
}

#[link(name = "GameController", kind = "framework")]
extern "C" {}

#[link(name = "Foundation", kind = "framework")]
extern "C" {}

fn sel(name: &CStr) -> Id {
    unsafe { sel_registerName(name.as_ptr()) }
}

/// [obj name], returning an object (nil-safe: nil gives nil)
fn obj(o: Id, name: &CStr) -> Id {
    if o.is_null() {
        return o;
    }
    let f: extern "C" fn(Id, Id) -> Id = unsafe { std::mem::transmute(objc_msgSend as *const ()) };
    f(o, sel(name))
}

fn float(o: Id, name: &CStr) -> f32 {
    if o.is_null() {
        return 0.0;
    }
    let f: extern "C" fn(Id, Id) -> f32 = unsafe { std::mem::transmute(objc_msgSend as *const ()) };
    f(o, sel(name))
}

fn boolean(o: Id, name: &CStr) -> bool {
    if o.is_null() {
        return false;
    }
    let f: extern "C" fn(Id, Id) -> i8 = unsafe { std::mem::transmute(objc_msgSend as *const ()) };
    f(o, sel(name)) != 0
}

fn count(o: Id) -> usize {
    if o.is_null() {
        return 0;
    }
    let f: extern "C" fn(Id, Id) -> usize = unsafe { std::mem::transmute(objc_msgSend as *const ()) };
    f(o, sel(c"count"))
}

fn at(o: Id, i: usize) -> Id {
    let f: extern "C" fn(Id, Id, usize) -> Id = unsafe { std::mem::transmute(objc_msgSend as *const ()) };
    f(o, sel(c"objectAtIndex:"), i)
}

fn pressed(pad: Id, button: &CStr) -> bool {
    boolean(obj(pad, button), c"isPressed")
}

/// The first connected controller with a full gamepad layout, read now:
/// (left stick x, right trigger, left trigger, A, Y, menu, R1, L1), or None.
pub struct GcReading {
    pub steer: f32,
    pub throttle: f32,
    pub brake: f32,
    pub fire: bool,
    pub starter: bool,
    pub start: bool,
    pub r1: bool,
    pub l1: bool,
}

pub fn read() -> Option<GcReading> {
    unsafe {
        let pool = objc_autoreleasePoolPush();
        let r = read_inner();
        objc_autoreleasePoolPop(pool);
        r
    }
}

unsafe fn read_inner() -> Option<GcReading> {
    let class = objc_getClass(c"GCController".as_ptr());
    let list = obj(class, c"controllers");
    for i in 0..count(list) {
        let pad = obj(at(list, i), c"extendedGamepad");
        if pad.is_null() {
            continue;
        }
        let stick = obj(pad, c"leftThumbstick");
        return Some(GcReading {
            steer: float(obj(stick, c"xAxis"), c"value"),
            throttle: float(obj(pad, c"rightTrigger"), c"value"),
            brake: float(obj(pad, c"leftTrigger"), c"value"),
            fire: pressed(pad, c"buttonA"),
            starter: pressed(pad, c"buttonY"),
            start: pressed(pad, c"buttonMenu"),
            // Circle (B) and Square (X) change gear too, as R1 and L1
            r1: pressed(pad, c"rightShoulder") || pressed(pad, c"buttonB"),
            l1: pressed(pad, c"leftShoulder") || pressed(pad, c"buttonX"),
        });
    }
    None
}
