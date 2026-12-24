// Chapter 2: functions. Run it with: go run run.go
package hello

// Greeting returns "Hello, <name>!".
func Greeting(name string) string {
	return "Hello, " + name + "!"
}

// TotalMinutes turns hours and minutes into minutes.
func TotalMinutes(hours, minutes int) int {
	return hours*60 + minutes
}

// HoursAndMinutes is the way back: how many full hours, and how many minutes are left over.
func HoursAndMinutes(total int) (int, int) {
	return total / 60, total % 60
}
