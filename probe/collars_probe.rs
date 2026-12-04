
// SCRATCH PROBE (never committed): the collars union's failure code and the kernel's words.
#[test]
fn zz_probe_collars() {
    all_fixes();
    let a = Body::from_smb(include_bytes!("data/issue_20408_hoop.smb").to_vec(), false).unwrap();
    let b = Body::from_smb(include_bytes!("data/issue_20408_back.smb").to_vec(), false).unwrap();
    let _ = session::take_failure_detail();
    let _ = session::take_failure_code();
    let r = union_copies(&a, &b);
    eprintln!("PROBE-COLLARS result {:?}", r.as_ref().map(Option::is_some));
    eprintln!("PROBE-COLLARS code {:?}", session::take_failure_code());
    eprintln!("PROBE-COLLARS detail {:?}", session::take_failure_detail());
}
