
// ---- SCRATCH PROBE (never committed) ----
#[test]
fn zz_probe_vertices() {
    let mut k = Kernel::default();
    let b = trimmed(&mut k);
    println!(
        "PROBE-VX counts {} {} {}",
        b.face_list().len(),
        b.edge_list().len(),
        b.vertex_list().len()
    );
    for (i, &v) in b.vertex_list().iter().enumerate() {
        let g = b.vertex(v).unwrap();
        let gap = end_gap(&k, &b, g.point);
        println!(
            "PROBE-VX {i} ({:?}, {:?}, {:?}, {:?}) gap {:?} 2gap {:?}",
            g.point.x, g.point.y, g.point.z, g.tolerance, gap, 2.0 * gap
        );
    }
}
