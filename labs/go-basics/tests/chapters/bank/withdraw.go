package main

import (
	"errors"
	"fmt"

	bank "labbox/lab/13-errors-in-depth"
	"labbox/lab/check/kit"
)

func withdraw() {
	for _, c := range [][3]int{{500, 200, 300}, {500, 500, 0}, {9000, 5000, 4000}} {
		balance, amount, want := c[0], c[1], c[2]
		call := kit.Call("Withdraw(%d, %d)", balance, amount)
		got, err := bank.Withdraw(balance, amount)
		if err != nil {
			why := ""
			if balance == amount {
				why = " Taking out everything is allowed."
			} else if errors.Is(err, bank.ErrInsufficientFunds) {
				why = " There is enough money: is the comparison the wrong way round?"
			}
			kit.Fail(fmt.Sprint(want, " and nil"), fmt.Sprint(got, " and an error"), "%s gave the error %q, but it should give %d and nil.%s", call, err, want, why)
		}
		if got != want {
			why := ""
			if got == balance+amount {
				why = " The amount leaves the balance: take it away."
			} else if got == balance {
				why = " The new balance is what is left: balance - amount."
			}
			kit.Fail(want, got, "%s gave %d, but it should be %d.%s", call, got, want, why)
		}
	}

	call := kit.Call("Withdraw(100, 250)")
	got, tooMuch := bank.Withdraw(100, 250)
	switch {
	case tooMuch == nil:
		kit.Fail("an error", fmt.Sprint(got, " and nil"), "%s gave %d and no error, but there are only 100 to take from.", call, got)
	case !errors.Is(tooMuch, bank.ErrInsufficientFunds):
		kit.Fail("true", "false", "%s gives the error %q, but errors.Is(err, ErrInsufficientFunds) is false: the sentinel error is not inside. The verb %%w of fmt.Errorf puts it there.", call, tooMuch)
	case got != 100:
		kit.Fail(100, got, "%s gives the right error, but a balance of %d. Nothing was taken out, so the balance is still 100.", call, got)
	}

	for _, amount := range []int{0, -50} {
		call := kit.Call("Withdraw(100, %d)", amount)
		got, err := bank.Withdraw(100, amount)
		switch {
		case err == nil:
			why := ""
			if got == 150 {
				why = " Taking out -50 put 50 in."
			}
			kit.Fail("an error", fmt.Sprint(got, " and nil"), "%s gave %d and no error, but an amount of 0 or less is a mistake of its own.%s", call, got, why)
		case errors.Is(err, bank.ErrInsufficientFunds):
			kit.Fail("an error of its own", err, "%s says there is not enough money, but there is. An amount of 0 or less needs an error of its own.", call)
		case got != 100:
			kit.Fail(100, got, "%s gives an error, which is right, but a balance of %d. Nothing was taken out, so the balance is still 100.", call, got)
		}
	}
	if tooMuch == bank.ErrInsufficientFunds {
		kit.Pass("Right in every case. One idea for later: you gave back ErrInsufficientFunds itself. Wrapped with fmt.Errorf and %w, the message can also say how much was asked for.")
	}
	kit.Pass("Right in every case: the caller can ask errors.Is(err, ErrInsufficientFunds), and no error ever changes the balance.")
}
