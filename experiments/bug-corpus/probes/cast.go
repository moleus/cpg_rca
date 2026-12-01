package main

import (
	"encoding/json"
	"github.com/spf13/cast"
	"os"
)

func main() {
	input := "18446744073709551615"
	if os.Args[1] == "normal" {
		input = "12"
	}
	value, err := cast.ToUint64E(input)
	var message string
	if err != nil {
		message = err.Error()
	}
	json.NewEncoder(os.Stdout).Encode(map[string]interface{}{"value": value, "error": message})
}
