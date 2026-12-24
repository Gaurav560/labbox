// Chapter 17: tests for FormatETA. Run them with: go test
package eta

import "testing"

func TestFormatETA(t *testing.T) {
	cases := []struct {
		minutes int
		want    string
	}{
		{45, "45 min"},
		// TODO (task test_eta): more rows that catch any wrong change, and a test of its own for negative minutes.
	}
	for _, c := range cases {
		got, err := FormatETA(c.minutes)
		if err != nil || got != c.want {
			t.Errorf("FormatETA(%d) = %q, %v; want %q", c.minutes, got, err, c.want)
		}
	}
}
