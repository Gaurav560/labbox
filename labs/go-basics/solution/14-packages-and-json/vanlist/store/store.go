// Package store keeps the list of a van's parcels in a file, as JSON.
package store

import (
	"encoding/json"
	"os"
)

// Save writes the list into the file. An old file of that name is replaced.
func Save(path string, ids []string) error {
	data, err := json.MarshalIndent(ids, "", "  ")
	if err != nil {
		return err
	}
	return os.WriteFile(path, data, 0o644)
}

// Load reads such a file back.
func Load(path string) ([]string, error) {
	data, err := os.ReadFile(path)
	if err != nil {
		return nil, err
	}
	var ids []string
	if err := json.Unmarshal(data, &ids); err != nil {
		return nil, err
	}
	return ids, nil
}
