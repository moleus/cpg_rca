#!/usr/bin/env bash
# Build both probes and one OpenSearch server JAR from pinned inputs.
set -euo pipefail

work=$(realpath -m "${1:?work directory}")
source_dir=$(realpath "${2:?OpenSearch source directory}")
variant=${3:?suspect or fixed}
case "$variant" in suspect|fixed) ;; *) exit 2 ;; esac

image=opensearchproject/opensearch@sha256:466a49f379bb8889af29d615475e69b7b990898c6987d28470cd7105df9046ff
revision=aaa555453f4713d652b52436874e11ba258d8f03
patch=9b2ebbdb49621f25ff4bcb7736ce8ce2d281395a
test "$(git -C "$source_dir" rev-parse HEAD)" = "$revision"
git -C "$source_dir" diff --exit-code HEAD
if [[ -e "$work" ]]; then
    printf 'Use a new work directory: %s\n' "$work" >&2
    exit 1
fi
agent_dir=$(cd "$(dirname "$0")" && pwd)
java_bin="${JAVA_HOME_17_X64:-${JAVA_HOME:?Java 17 is required}}/bin"

mkdir -p "$work/entry" "$work/callsites" "$work/compiled"
for agent in MethodEntry CallSite; do
    case "$agent" in MethodEntry) classes=entry; jar_name=method-agent ;; CallSite) classes=callsites; jar_name=callsite-agent ;; esac
    "$java_bin/javac" --add-exports java.base/jdk.internal.org.objectweb.asm=ALL-UNNAMED \
        -d "$work/$classes" "$agent_dir/${agent}Agent.java"
    printf 'Premain-Class: rca.%sAgent\n' "$agent" > "$work/$jar_name.manifest"
    "$java_bin/jar" cfm "$work/$jar_name.jar" "$work/$jar_name.manifest" -C "$work/$classes" .
done
cat > "$work/agent.policy" <<'EOF'
grant codeBase "file:/measure/method-agent.jar" {
    permission java.net.SocketPermission "127.0.0.1:1024-", "accept";
    permission java.lang.RuntimePermission "accessClassInPackage.jdk.internal.org.objectweb.asm";
};
grant codeBase "file:/measure/callsite-agent.jar" {
    permission java.net.SocketPermission "127.0.0.1:1024-", "accept";
    permission java.lang.RuntimePermission "accessClassInPackage.jdk.internal.org.objectweb.asm";
};
EOF

docker pull "$image"
docker image inspect "$image" > "$work/image.json"
docker create --name rca-os-image "$image"
trap 'docker rm -f rca-os-image >/dev/null 2>&1 || true' EXIT
docker cp rca-os-image:/usr/share/opensearch/lib "$work/lib"
docker rm rca-os-image
trap - EXIT

processor=server/src/main/java/org/opensearch/search/aggregations/BucketCollectorProcessor.java
deferrer=server/src/main/java/org/opensearch/search/aggregations/bucket/BestBucketsDeferringCollector.java
if [[ "$variant" == fixed ]]; then
    curl -fsSL --retry 4 "https://github.com/opensearch-project/OpenSearch/commit/$patch.patch" -o "$work/fix.patch"
    git -C "$source_dir" apply --include="$processor" --include="$deferrer" "$work/fix.patch"
    diff -u <(printf '%s\n' "$processor" "$deferrer") <(git -C "$source_dir" diff --name-only)
fi
git -C "$source_dir" diff --binary > "$work/production.patch"
"$java_bin/javac" --release 11 -proc:none -cp "$work/lib/*" -d "$work/compiled" \
    "$source_dir/$processor" "$source_dir/$deferrer"
cp "$work/lib/opensearch-2.14.0.jar" "$work/server.jar"
"$java_bin/jar" uf "$work/server.jar" -C "$work/compiled" .
printf '%s\n' "$revision" > "$work/source-revision.txt"
printf '%s\n' "$variant" > "$work/variant.txt"
