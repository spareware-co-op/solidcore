
// SCRATCH PROBE (never committed): the join of the insert tangent to the floor at a corner
// round, its failure code and the kernel's words reported instead of unwrapped.
#[test]
fn zz_probe_insert() {
    all_fixes();
    for ym in [200.0, 100.0] {
        let bin = pocketed_bin();
        let insert = insert_flush_with_a_wall(ym);
        let _ = session::take_failure_detail();
        let _ = session::take_failure_code();
        let r = boolean(bin, insert, BooleanOp::Union);
        let code = session::take_failure_code();
        let detail = session::take_failure_detail();
        eprintln!("PROBE1 ym {ym} result {:?}", r.as_ref().map(Option::is_some));
        eprintln!("PROBE1 ym {ym} code {code:?}");
        eprintln!("PROBE1 ym {ym} detail {detail:?}");
        if let Ok(Some(j)) = r {
            let (rec, _) = j.to_record().unwrap();
            eprintln!(
                "PROBE1 ym {ym} joined faces {} edges {} vertices {} volume {:?}",
                rec.faces.len(),
                rec.edges.len(),
                rec.vertices.len(),
                j.volume(1e-11)
            );
        }
    }
}
