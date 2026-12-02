//! A flat face made on the loops of its curves lies on their plane exactly when every
//! point of the curves does. The plane's normal is Newell's sum over points of the loops
//! and its base point their average. Upstream sums Newell's terms in absolute coordinates,
//! `(y1 - y2) (z1 + z2)` and so on, and the rounding of the differences is multiplied by
//! the loops' height: the top cap of the cylinder of radius 0.5 and height 1 on the origin
//! came out on a plane with normal (2.1e-16, 0, 1) through z = 0.9999999999999999, while
//! its bottom cap, at height 0, was exact. Summed about a point of the loops, every term
//! of a loop at one height is exactly zero, and the plane is that height's exactly.
//! Every number below is compared exactly. (A circle's points are its rational B-spline's,
//! whose evaluation rounds a coordinate the circle holds constant, so a cap on a circle
//! at a height other than 0 can still be off its plane by a rounding: not this fix.)

#![allow(
    clippy::unwrap_used,
    clippy::expect_used,
    clippy::panic,
    clippy::indexing_slicing,
    clippy::float_cmp
)] // test helpers; exact comparison is the point of the test

use solidcore::curve::curve::Curve;
use solidcore::curve::line::Line;
use solidcore::geom::axis2_placement::Axis2Placement;
use solidcore::primitive::api_primitives::create_cylinder;
use solidcore::surface::surface::SurfaceKind;
use solidcore::sweep::api_brep::create_linear_sweep;
use solidcore::topology::trimming_tools::order_curves_into_loops;
use solidcore::{Brep, Kernel, Point3, Vec3};

/// The frames of the B-rep's planes, in face order.
fn planes(b: &Brep) -> Vec<Axis2Placement> {
    b.face_list()
        .iter()
        .filter_map(
            |&f| match b.face(f).unwrap().surface.as_ref().unwrap().kind() {
                SurfaceKind::Plane(p) => Some(*p.position()),
                _ => None,
            },
        )
        .collect()
}

/// Asserts that `plane` is square to z exactly, through height `z`.
fn assert_level(plane: &Axis2Placement, z: f64, what: &str) {
    assert!(
        plane.origin().z == z,
        "{what}: origin {:?}, want z exactly {z}",
        plane.origin()
    );
    assert!(
        plane.x_axis().z == 0.0 && plane.y_axis().z == 0.0,
        "{what}: axes {:?} {:?} leave the plane z = {z}",
        plane.x_axis(),
        plane.y_axis()
    );
    let n = plane.z_axis();
    assert!(
        n.x == 0.0 && n.y == 0.0 && n.z.abs() == 1.0,
        "{what}: normal {n:?}, want exactly (0, 0, 1) or its opposite"
    );
}

/// The heights of the B-rep's flat faces, which must be level, low to high.
fn level_heights(b: &Brep, what: &str) -> Vec<f64> {
    let mut heights = Vec::new();
    for plane in planes(b) {
        let z = plane.origin().z;
        assert_level(&plane, z, what);
        heights.push(z);
    }
    heights.sort_by(f64::total_cmp);
    heights
}

#[test]
fn a_cylinder_has_its_caps_square_to_its_axis() {
    // the cylinder of radius 0.5 and height 1 on the origin: its circles' points are all
    // at heights 0 and 1 exactly, and so must its caps be.
    let mut k = Kernel::default();
    let b = create_cylinder(&mut k, Point3::new(0.0, 0.0, 0.0), 0.5, 1.0).unwrap();
    assert_eq!(level_heights(&b, "cylinder"), [0.0, 1.0]);
}

#[test]
fn a_polygon_swept_square_to_its_plane_has_level_caps() {
    // a triangle and a square hole in it, at heights whose sums round, swept 3 along +z
    for z in [0.0, 1.0, 0.1, -2.7] {
        let what = format!("profile at z = {z}");
        let mut k = Kernel::default();
        let p = |x: f64, y: f64| Vec3::new(x, y, z);
        let seg = |a: Vec3, b: Vec3| Curve::from(Line::create_line_segment(3, a, b, None).unwrap());
        let corners = [p(-1.3, -0.7), p(2.1, -0.45), p(0.35, 1.9)];
        let hole = [p(0.1, 0.1), p(0.1, 0.3), p(0.3, 0.3), p(0.3, 0.1)];
        let mut curves = Vec::new();
        for ring in [&corners[..], &hole[..]] {
            for (i, &a) in ring.iter().enumerate() {
                curves.push(seg(a, ring[(i + 1) % ring.len()]));
            }
        }
        let refs: Vec<Option<&Curve>> = curves.iter().map(Some).collect();
        let b = create_linear_sweep(&mut k, &refs, Vec3::Z, 3.0, true).unwrap();
        // the seven sides are upright; the two caps are level, at z and z + 3
        let caps: Vec<Axis2Placement> = planes(&b)
            .into_iter()
            .filter(|plane| plane.z_axis().z.abs() > 0.5)
            .collect();
        assert_eq!(caps.len(), 2, "{what}");
        for cap in &caps {
            assert_level(cap, cap.origin().z, &what);
        }
        let mut heights: Vec<f64> = caps.iter().map(|c| c.origin().z).collect();
        heights.sort_by(f64::total_cmp);
        assert_eq!(heights, [z, z + 3.0], "{what}");
    }
}

#[test]
fn gen1108s_pyramid_base_lies_at_its_corners_height() {
    // goldens' `primitive.api_primitives` gen1108: the pyramid of length 7.776267663689849e8
    // on the base centre below, whose base is the four lines between these corners. The plane
    // fit takes each line as two segments, start to midpoint and midpoint to end, so it
    // averages eight points, every one at the corners' z. The original's running sum of eight
    // equal z is not 8 z: 3 z already rounds, and the sum ends a unit in the last place short,
    // so its base plane lies at -23.50604723351933, an ulp off its own corners (a count that
    // is a power of two does not make the sum exact). The cap plane takes the shared z exactly.
    let k = Kernel::default();
    let c = Point3::new(-15.022340623177953, -9.430966546264244, -23.506047233519332);
    let half = 7.776267663689849e8 / 2.0;
    let corners = [
        c + Vec3::new(-half, -half, 0.0),
        c + Vec3::new(half, -half, 0.0),
        c + Vec3::new(half, half, 0.0),
        c + Vec3::new(-half, half, 0.0),
    ];
    let curves: Vec<Curve> = (0..4)
        .map(|i| {
            Curve::from(
                Line::create_line_segment(3, corners[i], corners[(i + 1) % 4], None).unwrap(),
            )
        })
        .collect();
    let fit = order_curves_into_loops(&k, &curves, 1e-5).unwrap();
    assert_eq!(fit.loop_counts, [4]);
    assert_eq!(
        fit.plane_point.z, c.z,
        "the base plane through the corners' z"
    );
    assert_eq!(fit.plane_normal, Vec3::new(0.0, 0.0, 1.0));
    // the original's base point: the average of the eight segment starts, all at c.z
    let original = (0..8).fold(0.0, |sum, _| sum + c.z) / 8.0;
    assert_eq!(original, -23.50604723351933);
    assert_eq!(original.to_bits(), c.z.to_bits() - 1);
}

#[test]
fn a_loop_whose_segments_do_not_meet_keeps_the_original_sum() {
    // a unit square at z = 0.1 whose last side ends 1e-9 short of the first side's start: the
    // loop closes within the tolerance, but its segments do not meet exactly, so its Newell sum
    // is taken about the origin as the original takes it, and its x term, the sum of
    // (y1 - y2) (z1 + z2), is the gap times 0.2, not zero (about a point at z = 0.1 every such
    // term would be zero and the plane level)
    let k = Kernel::default();
    let p = |x: f64, y: f64| Vec3::new(x, y, 0.1);
    let seg = |a: Vec3, b: Vec3| Curve::from(Line::create_line_segment(3, a, b, None).unwrap());
    let curves = [
        seg(p(0.0, 0.0), p(1.0, 0.0)),
        seg(p(1.0, 0.0), p(1.0, 1.0)),
        seg(p(1.0, 1.0), p(0.0, 1.0)),
        seg(p(0.0, 1.0), p(0.0, 1e-9)),
    ];
    let fit = order_curves_into_loops(&k, &curves, 1e-5).unwrap();
    assert_eq!(fit.loop_counts, [4]);
    assert!(
        fit.plane_normal.x != 0.0 && fit.plane_normal.y == 0.0,
        "{:?}",
        fit.plane_normal
    );
    assert_eq!(fit.plane_point.z, 0.1);
}

#[test]
fn a_loop_level_in_any_coordinate_lies_on_it_exactly() {
    // the rectangle 2 by 4 at 0.1 in x, in y and in z: the fit's base point is the average of
    // the eight segment starts (four corners, four midpoints), whose other two coordinates
    // average exactly to 1 and 2, while eight times 0.1 summed one by one and divided by 8 is
    // 0.09999999999999999; the cap plane takes the shared 0.1 exactly, on every axis
    let k = Kernel::default();
    let seg = |a: Vec3, b: Vec3| Curve::from(Line::create_line_segment(3, a, b, None).unwrap());
    let original = (0..8).fold(0.0, |sum, _| sum + 0.1) / 8.0;
    assert_ne!(original, 0.1);
    for axis in 0..3 {
        // (u, v) in the rectangle, put on the two axes other than `axis`, at 0.1 on `axis`
        let at = |u: f64, v: f64| {
            let mut c = [0.0; 3];
            c[axis] = 0.1;
            c[(axis + 1) % 3] = u;
            c[(axis + 2) % 3] = v;
            Vec3::new(c[0], c[1], c[2])
        };
        let curves = [
            seg(at(0.0, 0.0), at(2.0, 0.0)),
            seg(at(2.0, 0.0), at(2.0, 4.0)),
            seg(at(2.0, 4.0), at(0.0, 4.0)),
            seg(at(0.0, 4.0), at(0.0, 0.0)),
        ];
        let fit = order_curves_into_loops(&k, &curves, 1e-5).unwrap();
        assert_eq!(fit.loop_counts, [4], "axis {axis}");
        assert_eq!(fit.plane_point, at(1.0, 2.0), "axis {axis}");
        let n = [fit.plane_normal.x, fit.plane_normal.y, fit.plane_normal.z];
        for (i, c) in n.iter().enumerate() {
            let want = if i == axis { 1.0 } else { 0.0 };
            assert_eq!(c.abs(), want, "axis {axis}: normal {n:?}");
        }
    }
}
