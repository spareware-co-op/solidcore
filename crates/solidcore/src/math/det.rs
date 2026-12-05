//! The transcendental functions, called through one module.
//!
//! The kernel calls these instead of `f64::sin`, `f64::exp`, `f64::powf` and the other
//! transcendental methods of `std`. `std` calls the platform's C math library: Apple's libm, glibc
//! (whose `x86_64` build picks an FMA variant by CPU), the MSVC CRT and wasm's libm round some
//! arguments differently, by one to a few ulps, so the same design built on two machines can
//! differ. With every call here, one pinned libm behind these functions gives every platform the
//! same bits (#13866).
//!
//! Fork (spareware-co-op/solidcore):
//! upstream calls the `std` method of each name here, so its bits are the platform C library's,
//! and on `x86_64` Linux the processor's as well: the C library there has a variant of `sin`,
//! `cos`, `asin`, `acos`, `atan2` and others that uses fused multiply-add, taken when the
//! processor has the instruction, and a plain one, taken when it has not, and the two round some
//! arguments differently in the last bit. Measured (spareware-co-op/spareware#1481) in
//! solidcore-ops' controlled sweep and its cut of a cylinder, `sin`, `cos`, `asin`, `acos` and
//! `atan2` give another last bit on some of the arguments met there; the cut's
//! boolean then takes another path, and without fused multiply-add the cut of the 343.8-degree
//! twist is no manifold solid. Each function here calls the pinned `libm` crate instead (the
//! Rust project's pure-Rust maths library, MIT, at the version this crate's `Cargo.toml` pins):
//! the same Rust code on every target, whose only processor-specific paths are the square root,
//! fused multiply-add and rounding instructions, each exact or correctly rounded (IEEE 754), so
//! every processor, and WebAssembly, gets the same bits.
//!
//! `sqrt`, `mul_add`, `abs`, `floor`, `ceil`, `round`, `trunc`, `min`, `max`, `copysign` and
//! `rem_euclid` stay `std`'s: IEEE 754 rounds them correctly, or they are exact, so every
//! platform agrees on them already. (`min` and `max` may return either zero for `-0.0` and
//! `0.0`; a value that must not depend on the sign of a zero compares instead.) [`powi`] is
//! num-traits' `pow` (MIT OR Apache-2.0, in the tree already through spade): plain repeated
//! multiplication, the same squares multiplied in the same order as `std`'s `powi` at run time
//! (the compiler's expansion of it, or the runtime's `__powidf2`), so the same bits, but never
//! folded at compile time through the compiling machine's C library `pow`, as the compiler folds
//! `powi` of constants; `libm` has no integer power.
//!
//! Not upstream (SMLib calls the platform's C library). Deviations: none. No recursion.

#![allow(clippy::disallowed_methods)] // the one caller of the methods clippy.toml bans

/// `sin x`.
#[inline]
#[must_use]
pub fn sin(x: f64) -> f64 {
    libm::sin(x)
}

/// `cos x`.
#[inline]
#[must_use]
pub fn cos(x: f64) -> f64 {
    libm::cos(x)
}

/// `(sin x, cos x)`: [`sin`] and [`cos`], each the same bits as alone.
#[inline]
#[must_use]
pub fn sin_cos(x: f64) -> (f64, f64) {
    (sin(x), cos(x))
}

/// `tan x`.
#[inline]
#[must_use]
pub fn tan(x: f64) -> f64 {
    libm::tan(x)
}

/// `asin x`, in `[-pi/2, pi/2]`; NaN outside `[-1, 1]`.
#[inline]
#[must_use]
pub fn asin(x: f64) -> f64 {
    libm::asin(x)
}

/// `acos x`, in `[0, pi]`; NaN outside `[-1, 1]`.
#[inline]
#[must_use]
pub fn acos(x: f64) -> f64 {
    libm::acos(x)
}

/// `atan x`, in `[-pi/2, pi/2]`.
#[inline]
#[must_use]
pub fn atan(x: f64) -> f64 {
    libm::atan(x)
}

/// The angle of `(x, y)`, in `[-pi, pi]` (`y.atan2(x)` of `std`: `y` first).
#[inline]
#[must_use]
pub fn atan2(y: f64, x: f64) -> f64 {
    libm::atan2(y, x)
}

/// `sinh x`.
#[inline]
#[must_use]
pub fn sinh(x: f64) -> f64 {
    libm::sinh(x)
}

/// `cosh x`.
#[inline]
#[must_use]
pub fn cosh(x: f64) -> f64 {
    libm::cosh(x)
}

/// `tanh x`.
#[inline]
#[must_use]
pub fn tanh(x: f64) -> f64 {
    libm::tanh(x)
}

/// `asinh x`.
#[inline]
#[must_use]
pub fn asinh(x: f64) -> f64 {
    libm::asinh(x)
}

/// `acosh x`; NaN below 1.
#[inline]
#[must_use]
pub fn acosh(x: f64) -> f64 {
    libm::acosh(x)
}

/// `atanh x`; NaN outside `[-1, 1]`.
#[inline]
#[must_use]
pub fn atanh(x: f64) -> f64 {
    libm::atanh(x)
}

/// `e^x`.
#[inline]
#[must_use]
pub fn exp(x: f64) -> f64 {
    libm::exp(x)
}

/// `2^x`.
#[inline]
#[must_use]
pub fn exp2(x: f64) -> f64 {
    libm::exp2(x)
}

/// `e^x - 1`, accurate near 0.
#[inline]
#[must_use]
pub fn exp_m1(x: f64) -> f64 {
    libm::expm1(x)
}

/// The natural logarithm.
#[inline]
#[must_use]
pub fn ln(x: f64) -> f64 {
    libm::log(x)
}

/// `ln(1 + x)`, accurate near 0.
#[inline]
#[must_use]
pub fn ln_1p(x: f64) -> f64 {
    libm::log1p(x)
}

/// The base-2 logarithm.
#[inline]
#[must_use]
pub fn log2(x: f64) -> f64 {
    libm::log2(x)
}

/// The base-10 logarithm.
#[inline]
#[must_use]
pub fn log10(x: f64) -> f64 {
    libm::log10(x)
}

/// The logarithm of `x` to `base`: `ln x / ln base`, as `std` defines `f64::log`.
#[inline]
#[must_use]
pub fn log(x: f64, base: f64) -> f64 {
    ln(x) / ln(base)
}

/// `x^y`.
#[inline]
#[must_use]
pub fn powf(x: f64, y: f64) -> f64 {
    libm::pow(x, y)
}

/// `x^n` for an integer `n`, by repeated multiplication (see the module's header): `x` squared
/// again and again, and the squares of `n`'s set bits multiplied from the lowest bit up; one over
/// that for a negative `n`.
#[inline]
#[must_use]
pub fn powi(x: f64, n: i32) -> f64 {
    // u32 to usize loses nothing on any target solidcore builds for.
    let power = num_traits::pow(x, n.unsigned_abs() as usize);
    if n.is_negative() {
        1.0 / power
    } else {
        power
    }
}

/// The cube root.
#[inline]
#[must_use]
pub fn cbrt(x: f64) -> f64 {
    libm::cbrt(x)
}

/// `sqrt(x^2 + y^2)` without overflow or underflow in the squares.
#[inline]
#[must_use]
pub fn hypot(x: f64, y: f64) -> f64 {
    libm::hypot(x, y)
}

#[cfg(test)]
mod tests {
    //! Fork (spareware-co-op/solidcore): each function is the pinned libm's (or, for [`powi`],
    //! num-traits' repeated multiplication), and gives the bits listed here on every processor.
    #![allow(clippy::float_cmp)] // the bits are the point
    use super::*;

    /// Arguments across the functions' ranges, among them the controlled sweep's twist angles.
    const ARGS: [f64; 12] = [
        0.0, -0.0, 1e-300, 0.1, 0.5, 0.75, 1.0, 1.5, 2.0, 7.25, -3.5, 1e10,
    ];

    fn same(a: f64, b: f64) -> bool {
        a.to_bits() == b.to_bits() || (a.is_nan() && b.is_nan())
    }

    #[test]
    fn each_function_is_the_pinned_libms() {
        for x in ARGS {
            for (name, got, want) in [
                ("sin", sin(x), libm::sin(x)),
                ("cos", cos(x), libm::cos(x)),
                ("tan", tan(x), libm::tan(x)),
                ("asin", asin(x), libm::asin(x)),
                ("acos", acos(x), libm::acos(x)),
                ("atan", atan(x), libm::atan(x)),
                ("atan2", atan2(x, 0.3), libm::atan2(x, 0.3)),
                ("sinh", sinh(x), libm::sinh(x)),
                ("cosh", cosh(x), libm::cosh(x)),
                ("tanh", tanh(x), libm::tanh(x)),
                ("asinh", asinh(x), libm::asinh(x)),
                ("acosh", acosh(x), libm::acosh(x)),
                ("atanh", atanh(x), libm::atanh(x)),
                ("exp", exp(x), libm::exp(x)),
                ("exp2", exp2(x), libm::exp2(x)),
                ("exp_m1", exp_m1(x), libm::expm1(x)),
                ("ln", ln(x), libm::log(x)),
                ("ln_1p", ln_1p(x), libm::log1p(x)),
                ("log2", log2(x), libm::log2(x)),
                ("log10", log10(x), libm::log10(x)),
                ("log", log(x, 3.0), libm::log(x) / libm::log(3.0)),
                ("powf", powf(x, 1.7), libm::pow(x, 1.7)),
                ("cbrt", cbrt(x), libm::cbrt(x)),
                ("hypot", hypot(x, 0.3), libm::hypot(x, 0.3)),
                ("sin_cos.0", sin_cos(x).0, libm::sin(x)),
                ("sin_cos.1", sin_cos(x).1, libm::cos(x)),
            ] {
                assert!(
                    same(got, want),
                    "{name}({x:e}): {got:e} against libm's {want:e}"
                );
            }
        }
    }

    /// `powi` multiplies the squares of the exponent's set bits from the lowest up, as `std`'s
    /// `powi` does at run time, and takes one over that for a negative exponent: so one over a
    /// power that overflows is zero, never the subnormal `pow` would give.
    #[test]
    fn powi_multiplies_the_squares_from_the_lowest_bit_up() {
        let x = 1.1_f64;
        let x2 = x * x;
        let x4 = x2 * x2;
        let x8 = x4 * x4;
        assert_eq!(powi(x, 0).to_bits(), 1.0_f64.to_bits());
        assert_eq!(powi(x, 1).to_bits(), x.to_bits());
        assert_eq!(powi(x, 2).to_bits(), x2.to_bits());
        assert_eq!(powi(x, 5).to_bits(), (x * x4).to_bits());
        assert_eq!(powi(x, 13).to_bits(), ((x * x4) * x8).to_bits());
        assert_eq!(powi(x, -5).to_bits(), (1.0 / (x * x4)).to_bits());
        assert_eq!(powi(x, -1).to_bits(), (1.0 / x).to_bits());
        assert_eq!(powi(2.0, -1074).to_bits(), 0);
        assert_eq!(powi(2.0, 1024), f64::INFINITY);
    }

    /// The same bits as `std`'s `powi` at run time (`black_box` keeps the compiler from folding
    /// it at compile time).
    #[test]
    fn powi_is_std_s_at_run_time() {
        for x in ARGS {
            for n in [-7, -2, -1, 0, 1, 2, 3, 8, 13, 31, 64] {
                let got = powi(x, n);
                let want = core::hint::black_box(x).powi(core::hint::black_box(n));
                assert!(
                    same(got, want),
                    "powi({x:e}, {n}): {got:e} against {want:e}"
                );
            }
        }
    }

    /// Arguments on which the C library's fused multiply-add and plain variants give another
    /// last bit, met in solidcore-ops' controlled sweep and its cut of a cylinder
    /// (spareware-co-op/spareware#1481), and the pinned libm's bits for each: the bits every
    /// processor gets here. Each comment gives the variants' bits, fused then plain; libm sides
    /// with either, so the old calls fail here with fused multiply-add and without it.
    #[test]
    fn the_bits_are_the_same_on_every_processor() {
        let x = f64::from_bits;
        let cases: [(&str, f64, u64); 11] = [
            // 0x3fe1_d614_a705_ceee, 0x3fe1_d614_a705_ceef
            ("sin", sin(x(0x3fe2_eb5b_c5d6_356d)), 0x3fe1_d614_a705_ceee),
            // 0x3fd7_c97e_a9de_fef6, 0x3fd7_c97e_a9de_fef7
            ("sin", sin(x(0x3fd8_5f34_10db_fa07)), 0x3fd7_c97e_a9de_fef6),
            // 0x3fee_7c89_393a_8d1e, 0x3fee_7c89_393a_8d1d
            ("cos", cos(x(0x3fd3_c334_f204_1b19)), 0x3fee_7c89_393a_8d1e),
            // both 0xbfef_7fc3_95e8_f9a4
            (
                "sin_cos.0",
                sin_cos(x(0x4012_2410_2052_4067)).0,
                0xbfef_7fc3_95e8_f9a4,
            ),
            // 0xbfc6_8f38_bc87_d0a2, 0xbfc6_8f38_bc87_d0a1
            (
                "sin_cos.1",
                sin_cos(x(0x4012_2410_2052_4067)).1,
                0xbfc6_8f38_bc87_d0a2,
            ),
            // 0x3fb6_0abb_a8dd_8ebd, 0x3fb6_0abb_a8dd_8ebe
            (
                "asin",
                asin(x(0x3fb6_03c3_7d2f_57ee)),
                0x3fb6_0abb_a8dd_8ebe,
            ),
            // 0x3fc6_2b35_3cfc_ea33, 0x3fc6_2b35_3cfc_ea32
            (
                "asin",
                asin(x(0x3fc6_0ee0_d210_392e)),
                0x3fc6_2b35_3cfc_ea33,
            ),
            // 0x3fd7_4c3b_5aa4_b90e, 0x3fd7_4c3b_5aa4_b90d
            (
                "acos",
                acos(x(0x3fed_e72e_565e_e60e)),
                0x3fd7_4c3b_5aa4_b90e,
            ),
            // 0x3fe4_f1a6_ce41_7633, 0x3fe4_f1a6_ce41_7634
            (
                "acos",
                acos(x(0x3fe9_6326_8673_227c)),
                0x3fe4_f1a6_ce41_7634,
            ),
            // 0x3fba_37c1_1e9f_610c, 0x3fba_37c1_1e9f_610d
            (
                "atan2",
                atan2(x(0x3fe3_a105_58dc_b083), x(0x4017_dfce_bc8a_9baf)),
                0x3fba_37c1_1e9f_610d,
            ),
            // 0x3fb6_57a1_7b78_49b8, 0x3fb6_57a1_7b78_49b7
            (
                "atan2",
                atan2(x(0x3fe0_bc47_8ac0_85fa), x(0x4017_e89d_a817_9ce5)),
                0x3fb6_57a1_7b78_49b7,
            ),
        ];
        for (name, got, bits) in cases {
            assert_eq!(got.to_bits(), bits, "{name}: {got:e}");
        }
    }
}
