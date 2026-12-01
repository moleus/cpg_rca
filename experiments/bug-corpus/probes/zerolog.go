package main

import (
	"github.com/rs/zerolog"
	"os"
)

func main() {
	sink := zerolog.ConsoleWriter{Out: os.Stderr, NoColor: true, PartsOrder: []string{"level", "message"}, PartsExclude: []string{"zone"}}
	logger := zerolog.New(sink)
	event := logger.Info()
	if os.Args[1] != "normal" {
		event = event.Str("zone", "meadow")
	}
	event.Msg("checkpoint reached")
}
