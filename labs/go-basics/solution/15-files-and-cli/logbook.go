//go:build ignore

// Chapter 15: one line from the keyboard goes into a file, behind today's date.
package main

import (
	"bufio"
	"fmt"
	"os"
	"time"
)

func main() {
	fmt.Print("What happened today? ")
	keyboard := bufio.NewScanner(os.Stdin)
	if !keyboard.Scan() {
		return
	}

	f, err := os.OpenFile("logbook.txt", os.O_APPEND|os.O_CREATE|os.O_WRONLY, 0o644)
	if err != nil {
		fmt.Println("could not open the logbook:", err)
		return
	}
	defer f.Close()
	day := time.Now().Format("2006-01-02")
	if _, err := fmt.Fprintln(f, day, keyboard.Text()); err != nil {
		fmt.Println("could not write:", err)
	}
}
