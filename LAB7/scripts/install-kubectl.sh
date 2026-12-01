#!/bin/sh
set -eu

if [ "$#" -ne 2 ]; then
    printf 'Usage: %s vMAJOR.MINOR.PATCH DESTINATION\n' "$0" >&2
    exit 2
fi

version=$1
dest=$2
if ! printf '%s\n' "$version" | grep -Eq '^v[0-9]+\.[0-9]+\.[0-9]+$'; then
    printf 'Expected exact kubectl version vMAJOR.MINOR.PATCH.\n' >&2
    exit 2
fi
case "$(uname -m)" in
    x86_64) arch=amd64 ;;
    aarch64) arch=arm64 ;;
    *) printf 'Unsupported Linux runner architecture.\n' >&2; exit 2 ;;
esac

tmpdir=$(mktemp -d)
trap 'rm -rf "$tmpdir"' EXIT
url="https://dl.k8s.io/release/$version/bin/linux/$arch/kubectl"
curl --proto '=https' --tlsv1.2 -fSL --retry 3 -o "$tmpdir/kubectl" "$url"
curl --proto '=https' --tlsv1.2 -fSL --retry 3 -o "$tmpdir/kubectl.sha256" "$url.sha256"
(
    cd "$tmpdir"
    printf '%s  kubectl\n' "$(cat kubectl.sha256)" | sha256sum -c -
)
install -m 0755 "$tmpdir/kubectl" "$dest"
