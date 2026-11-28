#!/usr/bin/env bash
# Build the scta-catalogue image for the cluster (linux/amd64).
#
#   scripts/build-image.sh            build and load locally as scta-catalogue:dev (to try it)
#   scripts/build-image.sh --push     build and push docker.io/jeffreycwitt/scta-catalogue:<commit> and :latest
#
# scta-theme has no git remote, so it is built from ../scta-theme into a wheel in vendor/ first.
# Refuses to push with uncommitted changes here or in scta-theme, so a tag always names a known state.
set -euo pipefail
cd "$(dirname "$0")/.."
THEME=../scta-theme
IMAGE=docker.io/jeffreycwitt/scta-catalogue

push=0; [[ "${1:-}" == --push ]] && push=1
if (( push )); then
  for d in . "$THEME"; do
    [[ -z "$(git -C "$d" status --porcelain)" ]] || { echo "uncommitted changes in $d; commit first" >&2; exit 1; }
  done
fi

rm -rf vendor && mkdir vendor
# From scta-theme's last commit (git archive), not its working folder: the wheel matches a commit, and
# nothing is written into ../scta-theme.
src=$(mktemp -d); trap 'rm -rf "$src"' EXIT
git -C "$THEME" archive HEAD | tar -x -C "$src"
python3 -m pip wheel --quiet --no-deps --wheel-dir vendor "$src"
echo "scta-theme $(git -C "$THEME" rev-parse --short HEAD): $(ls vendor)"

if (( push )); then
  tag=$(git rev-parse --short HEAD)
  docker buildx build --platform linux/amd64 -t "$IMAGE:$tag" -t "$IMAGE:latest" --push .
  echo "pushed $IMAGE:$tag (deploy: cd ../scta-nomad && scripts/deploy.sh scta-catalogue -var image_tag=$tag)"
else
  docker buildx build --platform linux/amd64 --load -t scta-catalogue:dev .
  echo "built scta-catalogue:dev (try: docker run --rm -p 8015:8000 -e SCTA_API_ORIGIN=https://scta.info scta-catalogue:dev)"
fi
