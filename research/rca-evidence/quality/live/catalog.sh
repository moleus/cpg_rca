#!/usr/bin/env bash
set -euo pipefail
code="$(cd "$(dirname "$0")" && pwd)"
tmp="${RCA_QUALITY:-/tmp/quality}"
mkdir -p "$tmp/code"
cd "$tmp"
if ! test -f source.tar.gz; then
 curl -fsSL --retry 3 'https://codeload.github.com/GoogleCloudPlatform/microservices-demo/tar.gz/ca90f3537ceae02e214de604f26c57e260ed9d44' -o source.tar.gz
fi
echo '9b077bdfb5b3e14c3c65241548f97079489662448c77f12e804f5aabf20f3651  source.tar.gz' | sha256sum -c -
tar xzf source.tar.gz -C code --strip-components=1 --wildcards '*/src/productcatalogservice/*'
cd code/src/productcatalogservice
cp "$code/catalog_test.go.in" quality_test.go
GOMAXPROCS=2 go test -count=1 -mod=readonly -run '^TestLogQuality$' -v . > "$tmp/catalog-results.log"
{
 echo "phase,calls,not_found,records"
 sed -n 's/^MEASURE //p' "$tmp/catalog-results.log"
} > "$code/catalog.csv"
cat "$code/catalog.csv"
