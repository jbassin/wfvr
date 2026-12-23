#!/bin/sh
# Rebuild data/wowsims/wowsimcli-low: WoWSims Forever v1.0.131 plus tools/lowsim.patch (character levels below 60).
# Needs in data/wowsims/ (or on PATH): go/ (go.dev, 1.27+), protoc/ (protocolbuffers/protobuf release),
# and src-v1.0.131/ (the source tarball of that tag). Usage: tools/build-lowsim.sh [workdir]
set -eu
ROOT=$(cd "$(dirname "$0")/.." && pwd)
D="$ROOT/data/wowsims"
W=${1:-$D/lowlevel-build}
export GOPATH="$D/gopath" GOCACHE="$D/gocache" GOTOOLCHAIN=local GOFLAGS=-modcacherw
[ -d "$D/go" ] && export GOROOT="$D/go"
export PATH="$D/go/bin:$GOPATH/bin:$D/protoc/bin:$PATH"
[ -e "$W" ] && { echo "$W already exists; remove it or name another folder" >&2; exit 1; }
cp -r "$D/src-v1.0.131" "$W"
cd "$W"
command -v protoc-gen-go >/dev/null || go install google.golang.org/protobuf/cmd/protoc-gen-go@v1.36.12
mkdir -p sim/core/proto
protoc -I=./proto --go_out=./sim/core ./proto/*.proto
patch -p1 <"$ROOT/tools/lowsim.patch"
go build --tags=with_db -o "$D/wowsimcli-low" ./cmd/wowsimcli
echo "built $D/wowsimcli-low"
