use ch17_generics::*;

#[test]
fn labbox_checks() {
    task("largest", || {
        let got = largest(&[2100.0, 2490.0, 1650.0]);
        if got != Some(2490.0) {
            return Err(differs("largest(&[2100.0, 2490.0, 1650.0]) should find the largest power, wherever it stands.", Some(2490.0), got));
        }
        let got = largest(&[204_u16, 512, 87]);
        if got != Some(512) {
            return Err(differs("largest(&[204_u16, 512, 87]) should find the largest fault code.", Some(512), got));
        }
        let got = largest(&['a', 'm', 'q']);
        if got != Some('q') {
            return Err(differs("largest(&['a', 'm', 'q']) should find the latest letter, here the last one.", Some('q'), got));
        }
        let got = largest(&[-8.0, -12.0]);
        if got != Some(-8.0) {
            return Err(differs("largest(&[-8.0, -12.0]) should find the largest number, here the first one.", Some(-8.0), got));
        }
        trying("largest(&[])");
        let got = largest::<f64>(&[]);
        if got.is_some() {
            return Err(differs("An empty list has no largest item.", None::<f64>, got));
        }
        Ok("One function, checked once, working for f64, u16 and char.".into())
    });
    task("series_peak", || {
        let mut s: Series<u16> = Series::new("faults");
        trying("peak() for a series without values");
        if s.peak().is_some() {
            return Err(differs("A series without values has no peak.", None::<u16>, s.peak()));
        }
        for code in [204, 512, 87] {
            s.push(code);
        }
        trying("peak() for the series 204, 512, 87");
        if s.peak() != Some(512) {
            return Err(differs("The peak of the series 204, 512, 87 is its largest value.", Some(512), s.peak()));
        }
        Ok("A generic struct's method reused the generic function: no copy of the logic.".into())
    });
}
