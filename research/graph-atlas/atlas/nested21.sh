set -euo pipefail
export GIT_NO_LAZY_FETCH=1 GIT_NO_REPLACE_OBJECTS=1
P="$1/nested/maven.git"
mkdir -p "$1/nested"
if ! test -d "$P"; then
    git init --quiet --bare "$P"
    git -C "$P" remote add origin https://github.com/apache/maven.git
    git -C "$P" config remote.origin.promisor true
    git -C "$P" config remote.origin.partialclonefilter blob:none
fi
test "$(git -C "$P" config --get remote.origin.url)" = https://github.com/apache/maven.git
for rev in 9366ea7ba16c834e5fd74965dc10c184ca0ccb50 b0d9497595d7ba6d825d07d0f252fff71b9a2635; do
    if ! git -C "$P" cat-file -e "$rev^{commit}" 2>/dev/null; then
        git -C "$P" -c http.version=HTTP/1.1 fetch --quiet --filter=blob:none --depth=1 --no-tags origin "$rev"
    fi
    git -C "$P" cat-file -e "$rev^{tree}"
done
