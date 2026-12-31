#!/bin/sh
# Build upstream releases without changing their tracked sources.
set -eu
cd "$(dirname "$0")/.."
deps="$PWD/.deps"
mkdir -p "$deps/src" "$deps/bin"
jobs=${JOBS:-2}

while read -r name repo revision release; do
    dir="$deps/src/$name"
    echo "Preparing $name $release ($revision)"
    if [ ! -d "$dir/.git" ]; then
        git init -q "$dir"
        git -C "$dir" remote add origin "https://github.com/$repo.git"
    fi
    if ! git -C "$dir" rev-parse --quiet --verify HEAD >/dev/null; then
        git -C "$dir" fetch --depth=1 origin "$revision"
        git -C "$dir" checkout -q --detach "$revision"
    fi
    if [ "$(git -C "$dir" rev-parse HEAD)" != "$revision" ] ||
       ! git -C "$dir" diff --quiet HEAD --; then
        echo "Expected a clean checkout of $revision in $dir" >&2
        exit 1
    fi
    (
        cd "$dir"
        case "$name" in
        cadical|kissat)
            ./configure
            make -j"$jobs"
            cp "build/$name" "$deps/bin/$name"
            ;;
        minisat)
            # The 2.2.0 friend declaration needs -fpermissive on modern GCC.
            g++ -I. -O3 -DNDEBUG -std=gnu++98 -fpermissive \
                -D__STDC_LIMIT_MACROS -D__STDC_FORMAT_MACROS \
                simp/Main.cc simp/SimpSolver.cc core/Solver.cc \
                utils/System.cc utils/Options.cc -lz -o "$deps/bin/minisat"
            ;;
        drat-trim)
            gcc -std=gnu99 -O2 drat-trim.c -o "$deps/bin/drat-trim"
            gcc -std=gnu99 -O2 -DLONGTYPE lrat-check.c -o "$deps/bin/lrat-check"
            ;;
        esac
    ) </dev/null
done < bench/references.lock
echo "Built reference tools in $deps/bin"
