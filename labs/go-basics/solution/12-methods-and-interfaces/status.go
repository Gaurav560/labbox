//go:build ignore

// Chapter 12: a type of its own for the status of a parcel.
package main

import "fmt"

type Status int

const (
	AtDepot Status = iota
	OnTheVan
	Delivered
)

func (s Status) String() string {
	switch s {
	case AtDepot:
		return "at the depot"
	case OnTheVan:
		return "on the van"
	case Delivered:
		return "delivered"
	}
	return fmt.Sprintf("unknown status %d", int(s))
}

type Parcel struct {
	ID     string
	Status Status
}

func main() {
	p := Parcel{ID: "P-101"}
	fmt.Println(p.Status, int(p.Status))
	p.Status = OnTheVan
	fmt.Println(p, p.Status == Delivered)
}
