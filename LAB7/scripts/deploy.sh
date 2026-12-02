#!/bin/sh
set -eu

if [ "$#" -ne 3 ]; then
    printf 'Usage: %s CONTEXT tap-staging|tap-production REGISTRY/PATH@sha256:DIGEST\n' "$0" >&2
    exit 2
fi
context=$1
namespace=$2
image=$3
[ -n "$context" ] || { printf 'Kubernetes context must be specified.\n' >&2; exit 2; }
case "$namespace" in
    tap-staging|tap-production) ;;
    *) printf 'Unexpected namespace: %s\n' "$namespace" >&2; exit 2 ;;
esac
invalid_image() {
    printf 'Expected immutable registry image reference with sha256 digest.\n' >&2
    exit 2
}
case "$image" in
    *[!a-z0-9._:/@-]*) invalid_image ;;
esac
if ! printf '%s\n' "$image" | grep -Eq '^[a-z0-9][a-z0-9.:-]*/([a-z0-9]+([._-]+[a-z0-9]+)*/)*[a-z0-9]+([._-]+[a-z0-9]+)*@sha256:[0-9a-f]{64}$'; then
    invalid_image
fi

project=$(CDPATH='' cd -- "$(dirname -- "$0")/../.." && pwd)
tmpdir=$(mktemp -d)
trap 'rm -rf "$tmpdir"' EXIT
kubectl kustomize "$project/LAB7/k8s" > "$tmpdir/base.yaml"
cat > "$tmpdir/kustomization.yaml" <<KUSTOMIZATION
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
resources:
  - base.yaml
images:
  - name: localhost/tap-board
    newName: ${image%@*}
    digest: ${image#*@}
KUSTOMIZATION
kubectl kustomize "$tmpdir" > "$tmpdir/rendered.yaml"
if ! sed -n 's/^[[:space:]]*\(-[[:space:]]*\)\{0,1\}image: *//p' "$tmpdir/rendered.yaml" | grep -Fqx "$image"; then
    printf 'Rendered manifest does not contain the exact image: %s\n' "$image" >&2
    exit 1
fi

kube() {
    kubectl --context "$context" --namespace "$namespace" "$@"
}

printf 'Deploying %s to context %s, namespace %s\n' "$image" "$context" "$namespace"
kube apply -f "$tmpdir/rendered.yaml"
kube rollout status deployment/vakulenko-app --timeout=300s
actual=$(kube get deployment/vakulenko-app -o 'jsonpath={.spec.template.spec.containers[?(@.name=="vakulenko-web")].image}')
if [ "$actual" != "$image" ]; then
    printf 'Deployment image mismatch: %s\n' "$actual" >&2
    exit 1
fi
printf 'Deployment image verified: %s\n' "$actual"
