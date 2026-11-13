#![allow(non_snake_case)]

use crate::game::drawing::AnimateTyres;
use crate::game::sound::FlushSoundBuffers;
use crate::game::text::PrintToken;
use crate::state::GameState;
use crate::symbols as S;

const START_USER_T1: usize = S::cust3 + 0x1F;
const START_SYS_T1: usize = S::cust3 + 0x29;

const SH_ULA_TOP: usize = S::hand1 + 2;
const SH_PALETTE0: usize = S::hand2 + 3;
const SH_ULA_SKY: usize = S::hand5 + 2;
const SH_SKY: usize = S::hand6;
const SH_PALETTE2: usize = S::hand8 + 3;
const SH_PALETTE3: usize = S::hand10 + 3;
const SH_PALETTE4: usize = S::hand12 + 3;
const SH_TIMER2: usize = S::hand13 - 7;
const SH_LATCH: usize = S::hand13;

/// Move the point down the screen at which the palette changes from sky
/// to track, to follow the horizon as the track pitches: screenTimer1 =
/// &04D8 + (60 - horizonLine) * 64, with the offset kept to -11 .. +18 lines.
pub fn MoveHorizon(g: &mut GameState) {
    g.c = true;
    let mut a = g.sbc(60, g.m[S::horizonLine]);
    if g.n {
        g.cmp(a, 0xF5);
        if !g.c {
            a = g.nz(0xF5);
            g.c = true;
        }
    } else {
        g.cmp(a, g.code(S::hori1 + 1));
        if g.c {
            a = g.nz(g.code(S::hori1 + 5));
            g.c = false;
        }
    }
    let saved = g.php();
    g.m[S::U] = a;
    g.m[S::U] = g.ror(g.m[S::U]);
    let mut a = g.ror(0);
    g.plp(saved);
    g.m[S::U] = g.ror(g.m[S::U]);
    a = g.ror(a);
    g.c = false;
    g.m[S::screenTimer1] = g.adc(a, 0xD8);
    g.a = g.adc(0x04, g.m[S::U]);
    g.m[S::screenTimer1 + 1] = g.a;
}

/// Switch to mode 7 for the menus (printing token 46, which changes
/// mode with VDU codes), and print with OSWRCH from now on.
pub fn SetScreenMode7(g: &mut GameState) {
    g.a = g.nz(128);
    g.m[S::printMode] = g.a;
    g.x = g.nz(46);
    g.jsr(PrintToken);
}

/// Switch off the custom screen: put back the MOS interrupt handler,
/// stop the User VIA timer 1 interrupts, flush the sound buffers, and
/// change to mode 7.
pub fn KillCustomScreen(g: &mut GameState) {
    g.a = g.nz(g.m[S::irq1Address]);
    g.m[S::IRQ1V] = g.a;
    g.a = g.nz(g.m[S::irq1Address + 1]);
    g.m[S::IRQ1V + 1] = g.a;
    g.a = g.nz(0b0100_0000);
    g.sheila_write(0x6E, g.a);
    g.i = false;
    g.jsr(FlushSoundBuffers);
    SetScreenMode7(g);
}

/// Switch to the custom screen mode: program the CRTC and the ULA,
/// blank the palette (all black), then at the next vsync start the User VIA
/// timer 1 interrupt chain that switches the palette down the screen
/// (ScreenHandler, put on IRQ1V), and restart the MOS's 100 Hz timer.
pub fn SetCustomScreen(g: &mut GameState) {
    g.i = true;
    g.x = g.nz(13);
    loop {
        g.sheila_write(0x00, g.x);
        g.a = g.nz(g.m[S::screenRegisters + g.x as usize]);
        g.sheila_write(0x01, g.a);
        g.x = g.dec(g.x);
        if g.n {
            break;
        }
    }
    g.x = g.dec(g.x);
    g.m[S::screenSection] = g.x;
    g.i = false;
    g.a = g.nz(154);
    g.x = g.nz(0b1100_0100);
    g.osbyte();
    g.c = false;
    g.a = g.nz(0x07);
    loop {
        g.sheila_write(0x21, g.a);
        g.a = g.adc(g.a, 0x10);
        if g.c {
            break;
        }
    }
    g.i = true;
    g.a = g.nz(g.m[S::IRQ1V]);
    g.m[S::irq1Address] = g.a;
    g.a = g.nz(g.m[S::IRQ1V + 1]);
    g.m[S::irq1Address + 1] = g.a;
    g.a = g.nz(2);
    loop {
        g.wait(S::cust3);
        let ifr = g.sheila(0x4D);
        g.bit(g.a, ifr);
        if !g.z {
            break;
        }
    }
    g.a = g.nz(0b0100_0000);
    g.sheila_write(0x6B, g.a);
    let acr4b = g.sheila(0x4B);
    g.a = g.nz(g.a | acr4b);
    g.sheila_write(0x4B, g.a);
    g.a = g.nz(0b1100_0000);
    g.sheila_write(0x6E, g.a);
    g.sheila_write(0x4E, g.a);
    g.a = g.nz(0xD4);
    g.sheila_write(0x64, g.a);
    g.a = g.nz(0x11);
    g.wait(START_USER_T1);
    g.sheila_write(0x65, g.a);
    g.a = g.nz(0x01);
    g.sheila_write(0x46, g.a);
    g.a = g.nz(0x3D);
    g.wait(START_SYS_T1);
    g.sheila_write(0x45, g.a);
    g.a = g.nz(0x1E);
    g.sheila_write(0x46, g.a);
    g.sheila_write(0x66, g.a);
    g.a = g.nz(0x4E);
    g.sheila_write(0x47, g.a);
    g.sheila_write(0x67, g.a);
    g.a = g.nz((S::ScreenHandler >> 8) as u8);
    g.m[S::IRQ1V + 1] = g.a;
    g.a = g.nz((S::ScreenHandler & 0xFF) as u8);
    g.m[S::IRQ1V] = g.a;
    g.i = false;
}

/// The interrupt handler for the custom screen.
pub fn ScreenHandler(g: &mut GameState) {
    let ifr = g.sheila(0x6D);
    g.a = g.nz(ifr);
    g.a = g.nz(g.a & 0b0100_0000);
    if g.z {
        let target = (g.m[S::irq1Address] as usize) | ((g.m[S::irq1Address + 1] as usize) << 8);
        g.jump(target, g.s);
    }
    g.sheila_write(0x6D, g.a);
    g.a = g.nz(g.x);
    let pushed = g.a;
    g.a = g.nz(g.m[S::screenSection]);
    let mut label = if g.z {
        "hand1"
    } else if g.n {
        "hand4"
    } else {
        g.cmp(g.a, 2);
        if !g.c {
            "hand5"
        } else if g.z {
            "hand7"
        } else {
            g.cmp(g.a, 3);
            if g.z {
                "hand9"
            } else {
                "hand11"
            }
        }
    };

    if label == "hand4" {
        g.cmp(g.a, 0xFF);
        if !g.z {
            label = "hand14";
        } else {
            g.m[S::screenSection] = g.inc(g.m[S::screenSection]);
            label = "hand3";
        }
    }

    if label == "hand1" {
        g.a = g.nz(0b1000_1000);
        g.wait(SH_ULA_TOP);
        g.sheila_write(0x20, g.a);
        g.x = g.nz(15);
        loop {
            g.a = g.nz(g.m[S::paletteSection0 + g.x as usize]);
            g.wait(SH_PALETTE0);
            g.sheila_write(0x21, g.a);
            g.x = g.dec(g.x);
            if g.n {
                break;
            }
        }
        label = "hand3";
    }

    if label == "hand3" {
        g.a = g.nz(0xC4);
        g.x = g.nz(0x0F);
        label = "hand13";
    }

    if label == "hand5" {
        g.a = g.nz(0b1100_0100);
        g.wait(SH_ULA_SKY);
        g.sheila_write(0x20, g.a);
        g.c = false;
        g.a = g.nz(0x03);
        loop {
            g.wait(SH_SKY);
            g.sheila_write(0x21, g.a);
            g.a = g.adc(g.a, 0x10);
            if g.c {
                break;
            }
        }
        g.c = true;
        g.a = g.sbc(0x3C, g.m[S::screenTimer1]);
        g.m[S::screenTimer2] = g.a;
        g.a = g.sbc(0x15, g.m[S::screenTimer1 + 1]);
        g.m[S::screenTimer2 + 1] = g.a;
        g.a = g.nz(g.m[S::screenTimer1]);
        g.x = g.nz(g.m[S::screenTimer1 + 1]);
        label = if g.c { "hand13" } else { "hand7" };
    }

    if label == "hand7" {
        g.x = g.nz(15);
        loop {
            g.a = g.nz(g.m[S::paletteSection2 + g.x as usize]);
            g.wait(SH_PALETTE2);
            g.sheila_write(0x21, g.a);
            g.x = g.dec(g.x);
            if g.n {
                break;
            }
        }
        g.a = g.nz(g.m[S::screenTimer2]);
        g.x = g.nz(g.m[S::screenTimer2 + 1]);
        label = if !g.z { "hand13" } else { "hand9" };
    }

    if label == "hand9" {
        g.x = g.nz(3);
        loop {
            g.a = g.nz(g.m[S::paletteSection3 + g.x as usize]);
            g.wait(SH_PALETTE3);
            g.sheila_write(0x21, g.a);
            g.x = g.dec(g.x);
            if g.n {
                break;
            }
        }
        g.a = g.nz(0x00);
        g.x = g.nz(0x1E);
        label = "hand13";
    }

    if label == "hand11" {
        g.x = g.nz(3);
        loop {
            g.a = g.nz(g.m[S::paletteSection4 + g.x as usize]);
            g.wait(SH_PALETTE4);
            g.sheila_write(0x21, g.a);
            g.x = g.dec(g.x);
            if g.n {
                break;
            }
        }
        g.m[S::screenSection] = g.x;
        g.jsr(AnimateTyres);
        g.a = g.nz(0xFF);
        g.wait(SH_TIMER2);
        g.sheila_write(0x69, g.a);
        g.a = g.nz(0x16);
        g.x = g.nz(0x0B);
        label = "hand13";
    }

    if label == "hand13" {
        g.wait(SH_LATCH);
        g.sheila_write(0x67, g.x);
        g.sheila_write(0x66, g.a);
        g.m[S::screenSection] = g.inc(g.m[S::screenSection]);
    }

    g.a = g.nz(pushed);
    g.x = g.nz(g.a);
    g.a = g.m[0xFC];
    g.nz(g.a);
}

