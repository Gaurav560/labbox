package main

import (
	hello "labbox/lab/02-functions"
	"labbox/lab/check/kit"
)

func greeting() {
	for _, name := range []string{"Asha", "Kabir", "World", ""} {
		want := "Hello, " + name + "!"
		call := kit.Call("Greeting(%q)", name)
		got := hello.Greeting(name)
		if got == want {
			continue
		}
		why := kit.Differ(want, got)
		switch {
		case name == "":
			why = " With an empty name the comma, the space and the exclamation mark are still there."
		case got == "Hello, name!":
			why = " There name stands inside the quotes, so it is only a word. Take it out of them, and join the pieces with +."
		case got == "Hello, Asha!":
			why = " Asha was only the example. The name that comes in is in the parameter, name."
		}
		kit.Fail(want, got, "%s gave %q, but it should be %q.%s", call, got, want, why)
	}
	kit.Pass("Your first Go function works: a string goes in, a string comes out, and it is right for every name.")
}
