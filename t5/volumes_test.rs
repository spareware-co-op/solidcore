
// ---- SCRATCH PROBE (never committed) ----
#[test]
fn zz_probe_volumes() {
    let cases: [(&str, Feature, f64); 8] = [
        ("cylinder boss r8", cylinder_boss, 8.0),
        ("cylinder hole r8", cylinder_hole, 8.0),
        ("cylinder boss r1.9", cylinder_boss, 1.9),
        ("cylinder hole r1.9", cylinder_hole, 1.9),
        ("cone boss r8", cone_boss, 8.0),
        ("cone pit r8", cone_pit, 8.0),
        ("prism boss r8", prism_boss, 8.0),
        ("prism pocket r8", prism_pocket, 8.0),
    ];
    for (name, f, r) in cases {
        let (v, n) = rounded_with(f, r).unwrap();
        println!("PROBE-VOL {name}: {v:.17} {v:?} bits {} faces {n}", v.to_bits());
    }
    println!("PROBE-VOL column {:?}", column_under_footprint());
}
