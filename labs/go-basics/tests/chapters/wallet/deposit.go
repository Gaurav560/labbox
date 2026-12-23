package main

import (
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
		if w.Balance == 100 {
			why = "Deposit still changes a copy of the wallet. Look at the type of its receiver."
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
