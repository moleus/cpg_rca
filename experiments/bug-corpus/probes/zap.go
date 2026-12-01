package main

import (
	"go.uber.org/zap"
	"go.uber.org/zap/zapcore"
	"net/url"
	"os"
)

func main() {
	var value *url.URL
	if os.Args[1] == "normal" {
		value = &url.URL{Path: "parcel"}
	}
	core := zapcore.NewCore(zapcore.NewJSONEncoder(zapcore.EncoderConfig{MessageKey: "message"}), zapcore.AddSync(os.Stderr), zap.InfoLevel)
	zap.New(core).Info("checkpoint reached", zap.Stringer("optional", value))
}
