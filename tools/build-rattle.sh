#!/usr/bin/env bash
# Build with proofs enabled using an existing upstream Rattle checkout.
set -euo pipefail

repo=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
: "${RATTLE_ROOT:?Set RATTLE_ROOT to the absolute path of the anthropics/rattle checkout}"
upstream=$(cd "$RATTLE_ROOT/rattle" && pwd)

if [[ $(uname -s) != Linux || $(uname -m) != x86_64 ]]; then
    echo "Rattle requires x86-64 Linux." >&2
    exit 1
fi
if [[ ! -x "$upstream/build/rattle" ]]; then
    echo "Bootstrap upstream first: cd $upstream && ./bootstrap.sh" >&2
    exit 1
fi
command -v bazel >/dev/null
stage=$(mktemp -d "$upstream/bytcraftvm_local_XXXXXX")
trap 'rm -rf -- "$stage"' EXIT
package=$(basename "$stage")
cp -R "$repo/BUILD.bazel" "$repo/src" "$repo/specs" "$repo/proofs" "$stage/"
(
    cd "$upstream"
    bazel build "//$package:bytcraftvm"
)
mkdir -p "$repo/build"
cp "$upstream/bazel-bin/$package/bytcraftvm" "$repo/build/bytcraftvm"
printf 'Verified-build command completed. Binary: %s\n' "$repo/build/bytcraftvm"
