#!/bin/sh
set -eu

[ "$(uname -s)" = Linux ] || { printf 'Run this installer on the Linux VM.\n' >&2; exit 2; }
case "$(uname -m)" in
    x86_64)
        arch=amd64
        digest=c3752ad51a5a4015a113819c4eeb6e55a4d0e4b8e652494797532f6fc8161dd7
        ;;
    aarch64)
        arch=arm64
        digest=3ee05c82e5f9198928a4e86133608ba6a2c10a2244d6a7789e820f78319d640c
        ;;
    *)
        printf 'Unsupported architecture.\n' >&2
        exit 2
        ;;
esac

version=v0.51.0
archive="k9s_Linux_$arch.tar.gz"
tmpdir=$(mktemp -d)
trap 'rm -rf "$tmpdir"' EXIT
cd "$tmpdir"
curl --proto '=https' --tlsv1.2 -fSL --retry 3 -O "https://github.com/derailed/k9s/releases/download/$version/$archive"
printf '%s  %s\n' "$digest" "$archive" | sha256sum -c -
tar -xzf "$archive" k9s
sudo install -m 0755 k9s /usr/local/bin/k9s
/usr/local/bin/k9s version
