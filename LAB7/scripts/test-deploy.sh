#!/bin/sh
# Self-test for the deployment wrapper. It never contacts Kubernetes.
set -eu
script_dir=$(CDPATH='' cd -- "$(dirname -- "$0")" && pwd)
workdir=$(mktemp -d)
trap 'rm -rf "$workdir"' EXIT
export TAP_TEST_LOG="$workdir/calls"
export TAP_TEST_IMAGE=registry.example.org/course/labs@sha256:0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef
cat > "$workdir/kubectl" <<'MOCK'
#!/bin/sh
set -eu
printf '%s\n' "$*" >> "$TAP_TEST_LOG"
if [ "$1" = kustomize ]; then
    if [ -f "$2/base.yaml" ]; then
        grep -Fq 'newName: registry.example.org/course/labs' "$2/kustomization.yaml"
        grep -Fq 'digest: sha256:0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef' "$2/kustomization.yaml"
        printf 'spec:\n  containers:\n  - image: %s\n' "${TAP_TEST_RENDERED:-$TAP_TEST_IMAGE}"
    else
        [ -f "$2/kustomization.yaml" ]
        echo 'unrendered manifest fixture'
    fi
    exit 0
fi
[ "$1" = --context ] && [ "$2" = demo-context ] && [ "$3" = --namespace ] && [ "$4" = tap-staging ] || exit 96
shift 4
case "$1" in
    apply)
        [ "$2" = -f ] && grep -Fq "$TAP_TEST_IMAGE" "$3"
        ;;
    rollout)
        [ "$2" = status ] && [ "$3" = deployment/vakulenko-app ] && [ "$4" = --timeout=300s ]
        ;;
    get)
        [ "$2" = deployment/vakulenko-app ] && [ "$3" = -o ] || exit 96
        printf '%s' "${TAP_TEST_ACTUAL:-$TAP_TEST_IMAGE}"
        ;;
    *) exit 97 ;;
esac
MOCK
chmod +x "$workdir/kubectl"
export PATH="$workdir:$PATH"
cd "$workdir"

"$script_dir/deploy.sh" demo-context tap-staging "$TAP_TEST_IMAGE" > "$workdir/output"
grep -Fxq "Deployment image verified: $TAP_TEST_IMAGE" "$workdir/output"
grep -Fq -- '--context demo-context --namespace tap-staging apply -f' "$TAP_TEST_LOG"
grep -Fq -- '--context demo-context --namespace tap-staging rollout status' "$TAP_TEST_LOG"
printf '%s\n' 'PASS valid isolated deployment verifies the same digest'

fail_with() {
    expected=$1
    shift
    status=0
    "$script_dir/deploy.sh" "$@" > "$workdir/output" 2>&1 || status=$?
    [ "$status" -eq "$expected" ]
}

: > "$TAP_TEST_LOG"
fail_with 2 demo-context default "$TAP_TEST_IMAGE"
fail_with 2 demo-context tap-staging registry.example.org/course/labs:latest
multiline_image=$(printf '%s\n%s' "$TAP_TEST_IMAGE" 'unexpected second line')
fail_with 2 demo-context tap-staging "$multiline_image"
[ ! -s "$TAP_TEST_LOG" ]
printf '%s\n' 'PASS unrelated namespace, mutable tag and multiline reference are rejected before kubectl'

: > "$TAP_TEST_LOG"
export TAP_TEST_RENDERED=registry.example.org/course/labs:wrong
fail_with 1 demo-context tap-staging "$TAP_TEST_IMAGE"
grep -Fq 'Rendered manifest does not contain the exact image' "$workdir/output"
if grep -Fq 'apply -f' "$TAP_TEST_LOG"; then
    printf '%s\n' 'FAIL apply called for an invalid rendered image' >&2
    exit 1
fi
unset TAP_TEST_RENDERED
printf '%s\n' 'PASS wrong rendered image is rejected before apply'

: > "$TAP_TEST_LOG"
export TAP_TEST_ACTUAL=registry.example.org/course/labs:wrong
fail_with 1 demo-context tap-staging "$TAP_TEST_IMAGE"
grep -Fq 'Deployment image mismatch' "$workdir/output"
printf '%s\n' 'PASS post-rollout image mismatch fails the job'
