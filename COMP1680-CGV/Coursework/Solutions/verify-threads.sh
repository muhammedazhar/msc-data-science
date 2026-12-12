#!/bin/bash
# Checks that the OpenMP solver gives the same result at every thread count.
# The Jacobi iteration is deterministic, so any difference between thread
# counts means the parallel code has a data race.
#
# Usage: ./verify-threads.sh [source.c]   (default: jacobi2d-Step2.c)

SRC=${1:-jacobi2d-Step2.c}

# Determine the compiler to use
if command -v gcc-14 &> /dev/null; then
    COMPILER=gcc-14
else
    COMPILER=gcc
fi

WORKDIR=$(mktemp -d)
trap 'rm -rf "$WORKDIR"' EXIT

$COMPILER -std=c99 -fopenmp -O2 "$SRC" -o "$WORKDIR/jacobi2d" -lm
if [ $? -ne 0 ]; then
    echo "Compilation failed!"
    exit 1
fi

# Waiting threads sleep instead of spinning, so the check also finishes
# quickly on machines with fewer cores than threads.
export OMP_WAIT_POLICY=passive

status=0
for size in 20 150; do
    for threads in 1 2 4 8; do
        # The timing line differs on every run, so it is left out of the comparison
        OMP_NUM_THREADS=$threads "$WORKDIR/jacobi2d" $size $size 0.000100 \
            | grep -v "Execution time" > "$WORKDIR/out-${size}-${threads}.txt"
        if cmp -s "$WORKDIR/out-${size}-1.txt" "$WORKDIR/out-${size}-${threads}.txt"; then
            echo "PASS ${size}x${size} with ${threads} threads: $(head -n 1 "$WORKDIR/out-${size}-${threads}.txt")"
        else
            echo "FAIL ${size}x${size} with ${threads} threads: $(head -n 1 "$WORKDIR/out-${size}-${threads}.txt")"
            status=1
        fi
    done
done

if [ $status -eq 0 ]; then
    echo "All thread counts give the same result."
else
    echo "Results differ between thread counts."
fi
exit $status
