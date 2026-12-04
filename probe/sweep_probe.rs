
// SCRATCH PROBE (never committed): the touching profile's 343.8 degree cut, reported instead
// of asserted, its records written to files for reading.
#[test]
fn zz_probe_twist_cut() {
    let half_angle = PI / 9.0;
    let (s, c) = det::sin_cos(half_angle);
    let inner = [4.0, 0.0, 0.0];
    let lower = [6.0 * c, -6.0 * s, 0.0];
    let upper = [6.0 * c, 6.0 * s, 0.0];
    let profile = [
        Curve::Line {
            start: inner,
            end: lower,
        },
        Curve::Arc {
            center: [0.0; 3],
            axis: [0.0, 0.0, 1.0],
            reference: [1.0, 0.0, 0.0],
            radius: 6.0,
            start: -half_angle,
            end: half_angle,
        },
        Curve::Line {
            start: upper,
            end: inner,
        },
    ];
    session::set_thread_fixes(solidcraft_fixes::solidcraft_fix_names()).unwrap();
    for sign in [1.0, -1.0] {
        let twist = sign * 343.8_f64.to_radians();
        let laws = ControlledSweep {
            twist,
            ..ControlledSweep::default()
        };
        let (tool, _faces) =
            sweep_controlled(&profile, [0.0, 0.0, 1.0], &up(L), &laws).unwrap();
        let treport = tool.check(CheckLevel::All).unwrap();
        let (trec, _) = tool.to_record().unwrap();
        eprintln!(
            "PROBE2 {sign} tool valid {} faces {} edges {} vertices {} volume {:?}",
            treport.is_valid(),
            trec.faces.len(),
            trec.edges.len(),
            trec.vertices.len(),
            tool.volume(1e-8)
        );
        std::fs::write(format!("probe2-tool{sign}.txt"), format!("{trec:#?}")).unwrap();
        let cylinder = make_cylinder([0.0; 3], 6.0, L).unwrap();
        let cut = boolean(cylinder, tool, BooleanOp::Subtract);
        let cut = match cut {
            Ok(Some(cut)) => cut,
            other => {
                eprintln!(
                    "PROBE2 {sign} cut {other:?} detail {:?}",
                    session::take_failure_detail()
                );
                continue;
            }
        };
        eprintln!("PROBE2 {sign} cut manifold {:?}", cut.is_manifold_solid());
        let report = cut.check(CheckLevel::All).unwrap();
        eprintln!("PROBE2 {sign} cut valid {} text {}", report.is_valid(), report.text);
        match cut.to_record() {
            Ok((rec, _)) => {
                eprintln!(
                    "PROBE2 {sign} cut faces {} edges {} vertices {} volume {:?}",
                    rec.faces.len(),
                    rec.edges.len(),
                    rec.vertices.len(),
                    cut.volume(1e-8)
                );
                std::fs::write(format!("probe2-cut{sign}.txt"), format!("{rec:#?}")).unwrap();
            }
            Err(e) => eprintln!("PROBE2 {sign} cut record {e:?}"),
        }
    }
}
