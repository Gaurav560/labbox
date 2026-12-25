package main

import (
	"slices"
	"strings"

	manifest "labbox/lab/14-packages-and-json"
	"labbox/lab/check/kit"
)

func load_manifest() {
	kit.Call("LoadManifest for a van with two parcels")
	want := []manifest.Parcel{{ID: "P-1", Weight: 4, City: "Pune"}, {ID: "P-2", Weight: 9, City: "Goa"}}
	got, err := manifest.LoadManifest([]byte(`{"van":"Van 9","count":2,"parcels":[{"id":"P-1","weight_kg":4,"city":"Pune"},{"id":"P-2","weight_kg":9,"city":"Goa"}]}`))
	if err != nil {
		why := ""
		if strings.Contains(err.Error(), "cannot unmarshal object into Go value of type []") {
			why = " The JSON is a whole manifest, in braces, and not only its list. Unmarshal it into a Manifest, and give back its Parcels."
		}
		kit.Fail(want, err, "LoadManifest gave the error %q for good JSON with two parcels.%s", err, why)
	}
	if !slices.Equal(got, want) {
		kit.Fail(want, got, "for JSON with the parcels P-1 and P-2, LoadManifest gave %v, but it should be %v. After json.Unmarshal all of them are in the field Parcels of your manifest.", got, want)
	}

	kit.Call("LoadManifest for broken JSON")
	if got, err := manifest.LoadManifest([]byte(`{"van": oops}`)); err == nil {
		kit.Fail("an error", got, "the JSON {\"van\": oops} is broken, but LoadManifest gave no error. json.Unmarshal gives you one: pass it on.")
	}

	kit.Call("LoadManifest for a manifest without parcels")
	got, err = manifest.LoadManifest([]byte(`{"van":"Van 1"}`))
	switch {
	case err != nil:
		kit.Fail("[]", err, "a manifest without \"parcels\", {\"van\":\"Van 1\"}, gave the error %q, but it is allowed: it should give an empty slice and nil.", err)
	case got == nil:
		kit.Fail("[]Parcel{}", "nil", "a manifest without \"parcels\", {\"van\":\"Van 1\"}, gave a nil slice, but it should be an empty one. They print alike, but in JSON nil becomes null, and an empty slice becomes [].")
	case len(got) != 0:
		kit.Fail("[]", got, "a manifest without \"parcels\", {\"van\":\"Van 1\"}, gave %v, but it has none.", got)
	}
	kit.Pass("Right: good JSON becomes parcels, broken JSON becomes an error, and a van without parcels gives an empty slice, not nil.")
}
