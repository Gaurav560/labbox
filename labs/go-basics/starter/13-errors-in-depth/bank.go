// Chapter 13: errors in depth. Run it with: go run run.go
package bank

import "errors"

// ErrInsufficientFunds is returned (wrapped) when a withdrawal is bigger than the balance.
var ErrInsufficientFunds = errors.New("insufficient funds")

// TODO (task withdraw): the new balance. An amount of 0 or less is an error of its own. An amount bigger than the
// balance is an error with ErrInsufficientFunds inside. On any error, return the balance unchanged.
func Withdraw(balance, amount int) (int, error) {
	return balance, nil
}

// TODO (task parse_age): a whole number from 0 to 150. Text that is no number: an error with strconv's error inside.
// On any error, return 0.
func ParseAge(text string) (int, error) {
	return 0, nil
}
