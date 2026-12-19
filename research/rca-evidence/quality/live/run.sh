#!/usr/bin/env bash
set -euo pipefail
code="$(cd "$(dirname "$0")" && pwd)"
root="${RCA_QUALITY:-/tmp/quality}/local"
mkdir -p "$root"
cd "$root"
for f in middleware.go go.sum main.go
do
  curl -fsSL --retry 3 "https://raw.githubusercontent.com/GoogleCloudPlatform/microservices-demo/ca90f3537ceae02e214de604f26c57e260ed9d44/src/frontend/$f" -o "$f"
done
sha256sum -c <<'END'
f10cefaad03d8538a6b5ffce6089ca47b89a5ad9e1643bfa688a06763e3535be  middleware.go
5f81badde7f0a65ea04a3d04fe8fcd9a6db5603256170f07e655abfdba5f7f99  go.sum
e10089622885ed36cbcc85d4e3f97da5f4a9d7db18e1efdb2163ac95b0aaafa3  main.go
END
cat >go.mod <<'END'
module example.org/logtest
go 1.23
require (
 github.com/google/uuid v1.6.0
 github.com/sirupsen/logrus v1.9.3
 golang.org/x/sys v0.25.0
)
END
cp "$code/probe.go.in" probe.go
GOMAXPROCS=2 go build -mod=readonly -o run probe.go middleware.go
unset ENABLE_SINGLE_SHARED_SESSION
pids=()
for spec in 1-steady 6-steady 12-steady 12-burst
do
  ./run "${spec%-*}" "${spec#*-}" >"$spec.jsonl" &
  pids+=("$!")
done
for pid in "${pids[@]}"; do wait "$pid"; done
