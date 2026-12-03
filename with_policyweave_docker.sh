#!/bin/sh
# Run PolicyWeave on macOS with its official Linux Soufflé runtime.
set -eu
if [ "$#" -eq 0 ]; then
    echo "Usage: sh with_policyweave_docker.sh COMMAND [ARG ...]" >&2
    exit 2
fi

engine_dir=$(mktemp -d /private/tmp/policyweave-engine.XXXXXX)
engine_name="pw-harness-${engine_dir##*.}"

cleanup() {
    docker stop "$engine_name" >/dev/null 2>&1 || true
    rm -rf "$engine_dir"
}
trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

mkdir "$engine_dir/bin" "$engine_dir/work"
docker run --rm --detach --name "$engine_name" --network none \
    --mount "type=bind,src=$engine_dir/work,dst=$engine_dir/work" \
    --entrypoint /bin/sh policy-portin:local -c 'exec sleep infinity' >/dev/null

# Keep the SDK's prlimit arguments and execute only its native evaluator in Linux.
printf '#!/bin/sh\nexec docker exec %s prlimit "$@"\n' "$engine_name" > "$engine_dir/bin/prlimit"
chmod 700 "$engine_dir/bin/prlimit"
PATH="$engine_dir/bin:$PATH" TMPDIR="$engine_dir/work" "$@"
