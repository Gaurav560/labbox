package main

import (
	"reflect"

	wallet "labbox/lab/11-pointers"
	"labbox/lab/check/kit"
)

func deposit() {
	kit.Call("w.Deposit(50)")
	w := wallet.Wallet{Balance: 100}
	w.Deposit(50)
	w.Deposit(25)
	if w.Balance != 175 {
		why := ""
		_, byValue := reflect.TypeOf(w).MethodByName("Deposit") // only then a plain Wallet has it
		once := wallet.Wallet{Balance: 100}
		once.Deposit(10)
		switch {
		case w.Balance == 100 && byValue:
			why = "Deposit still changes a copy of the wallet. Look at the type of its receiver."
		case once.Balance == 10:
			why = "The old balance is lost: = puts the amount in its place. += adds the amount to what is there. (=+ is not the same: that is a = and a plus sign.)"
		case once.Balance == 90:
			why = "Every deposit took money out of the wallet, and it should put some in."
		case w.Balance == 100:
			why = "The receiver is right, w is the address of the wallet. But the body does not change what it points to, w.Balance. A new value for w itself, or for a variable of the method, is lost when the method ends."
		}
		kit.Fail(175, w.Balance, "a wallet with 100, then Deposit(50) and Deposit(25), has %d, but it should have 175. %s", w.Balance, why)
	}
	p := &wallet.Wallet{}
	p.Deposit(10)
	if p.Balance != 10 {
		kit.Fail(10, p.Balance, "an empty wallet reached through a pointer, then Deposit(10), has %d, but it should have 10.", p.Balance)
	}
	kit.Pass("Fixed: the method gets the address of the wallet now, so it changes the wallet itself and not a copy.")
}
