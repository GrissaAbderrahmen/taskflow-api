#!/usr/bin/env bash
# Deploy TaskFlow (API + Prometheus + Grafana + Jaeger) to a local kind cluster.
#
#   scripts/kind-deploy.sh                       # deploy the published image from GHCR
#   scripts/kind-deploy.sh taskflow-api:local    # deploy an image you built locally
#
# Used by the CI pipeline too, so local and CI deployments are the same.
set -euo pipefail

CLUSTER="${CLUSTER:-taskflow}"
PUBLISHED="ghcr.io/grissaabderrahmen/taskflow-api:latest"
IMAGE="${1:-$PUBLISHED}"

if ! kind get clusters | grep -qx "$CLUSTER"; then
  kind create cluster --name "$CLUSTER" --wait 120s
fi

# Images built locally are not in any registry, so copy them into the cluster nodes.
if [ "$IMAGE" != "$PUBLISHED" ]; then
  kind load docker-image "$IMAGE" --name "$CLUSTER"
fi

existing=$(kubectl -n taskflow get deployment taskflow-api -o name 2>/dev/null || true)
kubectl kustomize k8s | sed "s#$PUBLISHED#$IMAGE#g" | kubectl apply -f -
# Same tag, new image: restart so the pod picks up the new build.
if [ -n "$existing" ]; then
  kubectl -n taskflow rollout restart deployment/taskflow-api
fi
kubectl -n taskflow rollout status deployment/taskflow-api --timeout=180s
kubectl -n taskflow wait --for=condition=Available deployment --all --timeout=300s
kubectl -n taskflow get pods,services
