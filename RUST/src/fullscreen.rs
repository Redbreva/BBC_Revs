//! Full screen for the minifb window, through the Mac's own full-screen
//! mode (the green button's): minifb has no full-screen switch of its own,
//! but its window is an NSWindow, and asking that window to toggle full
//! screen needs only the Objective-C runtime, which every Mac app links.

use minifb::Window;

#[cfg(target_os = "macos")]
mod mac {
    use std::ffi::{c_void, CStr};

    #[link(name = "objc")]
    extern "C" {
        fn sel_registerName(name: *const std::ffi::c_char) -> *mut c_void;
        fn objc_msgSend();
    }

    fn sel(name: &CStr) -> *mut c_void {
        unsafe { sel_registerName(name.as_ptr()) }
    }

    pub fn send_u64(obj: *mut c_void, name: &CStr) -> u64 {
        let f: extern "C" fn(*mut c_void, *mut c_void) -> u64 =
            unsafe { std::mem::transmute(objc_msgSend as *const ()) };
        f(obj, sel(name))
    }

    pub fn send_ptr(obj: *mut c_void, name: &CStr, arg: *mut c_void) {
        let f: extern "C" fn(*mut c_void, *mut c_void, *mut c_void) =
            unsafe { std::mem::transmute(objc_msgSend as *const ()) };
        f(obj, sel(name), arg)
    }

    pub fn send_set_u64(obj: *mut c_void, name: &CStr, arg: u64) {
        let f: extern "C" fn(*mut c_void, *mut c_void, u64) =
            unsafe { std::mem::transmute(objc_msgSend as *const ()) };
        f(obj, sel(name), arg)
    }
}

/// NSWindowCollectionBehaviorFullScreenPrimary and NSWindowStyleMaskFullScreen
#[cfg(target_os = "macos")]
const FULL_SCREEN_PRIMARY: u64 = 1 << 7;
#[cfg(target_os = "macos")]
const STYLE_FULL_SCREEN: u64 = 1 << 14;

/// Let the window go full screen (and show the green button's full-screen option).
pub fn allow(window: &Window) {
    #[cfg(target_os = "macos")]
    {
        let w = window.get_window_handle();
        if !w.is_null() {
            let b = mac::send_u64(w, c"collectionBehavior");
            mac::send_set_u64(w, c"setCollectionBehavior:", b | FULL_SCREEN_PRIMARY);
        }
    }
    #[cfg(not(target_os = "macos"))]
    let _ = window;
}

/// Is the window full screen?
pub fn is_on(window: &Window) -> bool {
    #[cfg(target_os = "macos")]
    {
        let w = window.get_window_handle();
        !w.is_null() && mac::send_u64(w, c"styleMask") & STYLE_FULL_SCREEN != 0
    }
    #[cfg(not(target_os = "macos"))]
    {
        let _ = window;
        false
    }
}

/// Into or out of full screen.
pub fn toggle(window: &Window) {
    #[cfg(target_os = "macos")]
    {
        let w = window.get_window_handle();
        if !w.is_null() {
            mac::send_ptr(w, c"toggleFullScreen:", std::ptr::null_mut());
        }
    }
    #[cfg(not(target_os = "macos"))]
    let _ = window;
}
