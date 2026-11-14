//! The minifb window's own view, read and kept right through the
//! Objective-C runtime (Mac only, Apple silicon; elsewhere these do nothing
//! and minifb's own figures are used).
//!
//! minifb (0.27) learns the window's size only when a live drag ends, and
//! works out the mouse as if the title bar were always there; and its Metal
//! view can be left smaller than the window after a size change it does not
//! follow (zoom, full screen, tiling). That left an undrawn white strip at
//! the top, and the key strip's buttons answered only near their tops. So
//! the view is kept filling the window, the window keeps the picture's
//! proportions, and the mouse is read against the view itself.

use minifb::Window;

#[cfg(all(target_os = "macos", target_arch = "aarch64"))]
mod mac {
    use std::ffi::{c_void, CStr};

    pub type Id = *mut c_void;

    #[repr(C)]
    #[derive(Clone, Copy, PartialEq, Debug)]
    pub struct Rect {
        pub x: f64,
        pub y: f64,
        pub w: f64,
        pub h: f64,
    }

    #[repr(C)]
    #[derive(Clone, Copy)]
    pub struct Point {
        pub x: f64,
        pub y: f64,
    }

    #[repr(C)]
    #[derive(Clone, Copy)]
    pub struct Size {
        pub w: f64,
        pub h: f64,
    }

    #[link(name = "objc")]
    extern "C" {
        fn sel_registerName(name: *const std::ffi::c_char) -> Id;
        fn objc_msgSend();
    }

    fn sel(name: &CStr) -> Id {
        unsafe { sel_registerName(name.as_ptr()) }
    }

    pub fn obj(o: Id, name: &CStr) -> Id {
        if o.is_null() {
            return o;
        }
        let f: extern "C" fn(Id, Id) -> Id = unsafe { std::mem::transmute(objc_msgSend as *const ()) };
        f(o, sel(name))
    }

    pub fn rect(o: Id, name: &CStr) -> Rect {
        let f: extern "C" fn(Id, Id) -> Rect = unsafe { std::mem::transmute(objc_msgSend as *const ()) };
        f(o, sel(name))
    }

    pub fn set_rect(o: Id, name: &CStr, r: Rect) {
        let f: extern "C" fn(Id, Id, Rect) = unsafe { std::mem::transmute(objc_msgSend as *const ()) };
        f(o, sel(name), r)
    }

    pub fn set_size(o: Id, name: &CStr, s: Size) {
        let f: extern "C" fn(Id, Id, Size) = unsafe { std::mem::transmute(objc_msgSend as *const ()) };
        f(o, sel(name), s)
    }

    pub fn point(o: Id, name: &CStr) -> Point {
        let f: extern "C" fn(Id, Id) -> Point = unsafe { std::mem::transmute(objc_msgSend as *const ()) };
        f(o, sel(name))
    }

    pub fn convert(view: Id, p: Point) -> Point {
        let f: extern "C" fn(Id, Id, Point, Id) -> Point =
            unsafe { std::mem::transmute(objc_msgSend as *const ()) };
        f(view, sel(c"convertPoint:fromView:"), p, std::ptr::null_mut())
    }

    pub fn first(o: Id) -> Id {
        obj(obj(o, c"subviews"), c"firstObject")
    }

    pub fn flipped(o: Id) -> bool {
        let f: extern "C" fn(Id, Id) -> i8 = unsafe { std::mem::transmute(objc_msgSend as *const ()) };
        !o.is_null() && f(o, sel(c"isFlipped")) != 0
    }

    /// minifb's Metal view: the content view's first subview
    pub fn metal_view(w: Id) -> Id {
        first(obj(w, c"contentView"))
    }
}

/// Keep the window's content in the proportions w:h while it is dragged.
pub fn lock_aspect(window: &Window, w: usize, h: usize) {
    #[cfg(all(target_os = "macos", target_arch = "aarch64"))]
    {
        let win = window.get_window_handle();
        if !win.is_null() {
            mac::set_size(win, c"setContentAspectRatio:", mac::Size { w: w as f64, h: h as f64 });
        }
    }
    #[cfg(not(all(target_os = "macos", target_arch = "aarch64")))]
    let _ = (window, w, h);
}

/// Make minifb's views fill the window again if a size change left them short.
pub fn fit_view(window: &Window) {
    #[cfg(all(target_os = "macos", target_arch = "aarch64"))]
    {
        let win = window.get_window_handle();
        let child = mac::obj(win, c"contentView");
        let parent = mac::obj(child, c"superview");
        if child.is_null() || parent.is_null() {
            return;
        }
        let pb = mac::rect(parent, c"bounds");
        if mac::rect(child, c"frame") != pb {
            mac::set_rect(child, c"setFrame:", pb);
        }
        let view = mac::first(child);
        if !view.is_null() {
            let cb = mac::rect(child, c"bounds");
            if mac::rect(view, c"frame") != cb {
                mac::set_rect(view, c"setFrame:", cb);
            }
        }
    }
    #[cfg(not(all(target_os = "macos", target_arch = "aarch64")))]
    let _ = window;
}

/// The mouse in the drawing view: (x, y from the top, view width, view
/// height), in points, or None if this cannot be read here.
pub fn mouse_in_view(window: &Window) -> Option<(f32, f32, f32, f32)> {
    #[cfg(all(target_os = "macos", target_arch = "aarch64"))]
    {
        let win = window.get_window_handle();
        let view = mac::metal_view(win);
        if view.is_null() {
            return None;
        }
        let p = mac::convert(view, mac::point(win, c"mouseLocationOutsideOfEventStream"));
        let b = mac::rect(view, c"bounds");
        let y = if mac::flipped(view) { p.y } else { b.h - p.y };
        Some((p.x as f32, y as f32, b.w as f32, b.h as f32))
    }
    #[cfg(not(all(target_os = "macos", target_arch = "aarch64")))]
    {
        let _ = window;
        None
    }
}
