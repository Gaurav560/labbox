package main

import (
	"encoding/json"
	"fmt"
	"maps"
	"slices"
	"strings"

	manifest "labbox/lab/14-packages-and-json"
	"labbox/lab/check/kit"
)

func save_manifest() {
	kit.Call("SaveManifest(\"Van 7\", two parcels)")
	data, err := manifest.SaveManifest("Van 7", []manifest.Parcel{{ID: "P-1", Weight: 4, City: "Pune"}, {ID: "P-2", Weight: 9, City: "Goa"}})
	if err != nil {
		kit.Fail(nil, nil, "SaveManifest gave the error %q for a good van with two parcels.", err)
	}
	if len(data) == 0 {
		kit.Fail(nil, nil, "SaveManifest gave nothing back. Build a Manifest and turn it into JSON with json.Marshal.")
	}
	var got map[string]any
	if err := json.Unmarshal(data, &got); err != nil {
		kit.Fail(nil, nil, "SaveManifest gave %q, which is not a JSON object. Build a Manifest and turn it into JSON with json.Marshal.", data)
	}
	for _, key := range [][2]string{{"van", "Van"}, {"count", "Count"}, {"parcels", "Parcels"}} {
		if _, ok := got[key[0]]; ok {
			continue
		}
		why := ""
		if _, ok := got[key[1]]; ok {
			why = "It is there as \"" + key[1] + "\", the name of the field in Go. A json tag on the field gives it the other name."
		} else if len(got) > 0 {
			why = "Its keys are " + strings.Join(slices.Sorted(maps.Keys(got)), ", ") + ". Compare the tags with the task, and look whether every field is filled."
		} else if string(data) == "{}" {
			why = "It is empty: the package json sees only fields that begin with a capital letter. Leave the names Van, Count and Parcels, and give each field a tag."
		}
		kit.Fail(key[0], string(data), "the JSON has no key %q. %s", key[0], why)
	}
	const want = `{"van":"Van 7","count":2,"parcels":[{"id":"P-1","weight_kg":4,"city":"Pune"},{"id":"P-2","weight_kg":9,"city":"Goa"}]}`
	parcels, _ := got["parcels"].([]any)
	switch {
	case got["van"] != "Van 7":
		kit.Fail(want, string(data), "\"van\" is %q in the JSON, but SaveManifest was called with \"Van 7\".", fmt.Sprint(got["van"]))
	case got["count"] == "2":
		kit.Fail(want, string(data), "\"count\" is the text \"2\" in the JSON, and it should be the number 2. Take ,string out of its tag.")
	case got["count"] != 2.0:
		kit.Fail(want, string(data), "\"count\" is %v in the JSON, but there are 2 parcels. The function has to count them.", got["count"])
	case len(parcels) != 2:
		kit.Fail(want, string(data), "\"parcels\" should hold both parcels, but it holds %d.", len(parcels))
	}
	for i, id := range []string{"P-1", "P-2"} {
		if p, _ := parcels[i].(map[string]any); p["id"] != id {
			kit.Fail(want, string(data), "parcel %d of the JSON should have the id %q. Leave the struct Parcel and its tags as they were.", i+1, id)
		}
	}
	kit.Call("SaveManifest(\"Van 8\", nil)")
	data, err = manifest.SaveManifest("Van 8", nil)
	empty := map[string]any{}
	if json.Unmarshal(data, &empty); err != nil || len(empty) < 3 {
		kit.Fail(`"van", "count" and "parcels"`, string(data), "for a van without any parcels, SaveManifest gave %s, but its JSON has all three keys too, with a count of 0. (omitempty in a tag leaves out what is 0 or empty.)", string(data))
	}
	kit.Pass("The JSON has the right keys, the right count and every parcel. The struct tags chose the names.")
}
