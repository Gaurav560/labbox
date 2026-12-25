package main

import (
	"fmt"

	wallet "labbox/lab/11-pointers"
	"labbox/lab/check/kit"
)

func swap() {
	kit.Call("Swap(&x, &y)")
	x, y := 1, 2
	wallet.Swap(&x, &y)
	if x != 2 || y != 1 {
		why := ""
		switch {
		case x == 1 && y == 2:
			why = "Nothing moved. Without a star you exchange two addresses inside the function, and the numbers stay where they are."
		case x == 1 && y == 1:
			why = "y has its new number, and x still has its old one. Was the 2 overwritten before it was read? Or does one line work on a itself, without a star?"
		case x == y:
			why = "One number was overwritten before it was read. Keep it first, or do both in one line."
		}
		kit.Fail("x=2 y=1", fmt.Sprintf("x=%d y=%d", x, y), "x is 1 and y is 2. After Swap(&x, &y), x is %d and y is %d, but x should be 2 and y should be 1. %s", x, y, why)
	}
	kit.Call("Swap(&p, &q)")
	p, q := 30, -4
	wallet.Swap(&p, &q)
	if p != -4 || q != 30 {
		kit.Fail("p=-4 q=30", fmt.Sprintf("p=%d q=%d", p, q), "p is 30 and q is -4. After Swap(&p, &q), p is %d and q is %d, but p should be -4 and q should be 30. It has to work for any two numbers.", p, q)
	}
	kit.Call("Swap(&z, &z)")
	z := 5
	wallet.Swap(&z, &z)
	if z != 5 {
		kit.Fail(5, z, "z is 5. After Swap(&z, &z) it is %d, but a number swapped with itself must stay the same.", z)
	}
	kit.Pass("Right: the two numbers changed places, because you read and wrote what the pointers point to.")
}
