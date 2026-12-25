// The code that the learner's own tests run on in Check (chapter 17): FormatETA and NextStop as they should be, or, when
// the environment variable LABBOX_ETA asks for it, a FormatETA with one of three planted bugs.
package eta

import (
	"errors"
	"fmt"
	"os"
)

func FormatETA(minutes int) (string, error) {
	version := os.Getenv("LABBOX_ETA")
	if minutes < 0 {
		if version == "negative" { // no text and no error: a test that looks only at the text does not notice
			return "", nil
		}
		return "", errors.New("minutes cannot be negative")
	}
	if minutes < 60 || version == "border" && minutes <= 60 {
		return fmt.Sprintf("%d min", minutes), nil
	}
	if version == "nopad" {
		return fmt.Sprintf("%d h %d min", minutes/60, minutes%60), nil
	}
	return fmt.Sprintf("%d h %02d min", minutes/60, minutes%60), nil
}

func NextStop(index, count int) int {
	return (index + 1) % count
}
