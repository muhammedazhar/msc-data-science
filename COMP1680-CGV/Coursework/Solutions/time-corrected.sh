#!/bin/bash
# Times the corrected OpenMP solver (jacobi2d-Step3.c) on the machine it runs on.
#
# It repeats the measurements of jacobi2d-Step3.sh: three grid sizes, four
# optimisation levels and a range of thread counts. Each configuration runs
# several times and the best time is kept, because a shared machine adds
# noise to single runs. Thread counts above the number of cores are skipped.
#
# Usage: ./time-corrected.sh > timings-corrected.txt
#        RUNS=5 THREADS="1 2 4 8" ./time-corrected.sh

RUNS=${RUNS:-3}
CORES=$(nproc)
THREADS=${THREADS:-"1 2 4 8"}

if command -v gcc-14 &> /dev/null; then
    COMPILER=gcc-14
else
    COMPILER=gcc
fi

WORKDIR=$(mktemp -d)
trap 'rm -rf "$WORKDIR"' EXIT

for optmlvl in 0 1 2 3; do
    $COMPILER -std=c99 -fopenmp -O${optmlvl} jacobi2d-Step3.c -o "$WORKDIR/jacobi2d-O${optmlvl}" -lm
    if [ $? -ne 0 ]; then
        echo "Compilation failed at optimization level -O${optmlvl}!"
        exit 1
    fi
done

echo "Timings of the corrected solver, jacobi2d-Step3.c"
echo "Processor: $(lscpu | sed -n 's/^Model name: *//p'), ${CORES} cores"
echo "Compiler: $($COMPILER --version | head -n 1)"
echo "Each line is the best of ${RUNS} runs. Speedup is against one thread at the same optimisation level."
echo
printf "%-5s %-4s %-8s %-11s %-9s %-9s %-8s %s\n" grid opt threads iterations best_s worst_s speedup efficiency

for size in 150 200 250; do
    for optmlvl in 0 1 2 3; do
        base=""
        for threads in $THREADS; do
            if [ "$threads" -gt "$CORES" ]; then
                continue
            fi
            best=""
            worst=""
            for run in $(seq "$RUNS"); do
                out=$(OMP_NUM_THREADS=$threads "$WORKDIR/jacobi2d-O${optmlvl}" $size $size 0.000100)
                iter=$(echo "$out" | sed -n 's/^iter = \([0-9]*\).*/\1/p')
                secs=$(echo "$out" | sed -n 's/^Execution time: \([0-9.]*\) seconds/\1/p')
                best=$(echo "$secs ${best:-$secs}" | awk '{print ($1 < $2) ? $1 : $2}')
                worst=$(echo "$secs ${worst:-$secs}" | awk '{print ($1 > $2) ? $1 : $2}')
            done
            base=${base:-$best}
            echo "$size $optmlvl $threads $iter $best $worst $base" | awk '{
                printf "%-5s -O%-2s %-8s %-11s %-9.3f %-9.3f %-8.2f %.0f%%\n",
                    $1, $2, $3, $4, $5, $6, $7 / $5, 100 * $7 / $5 / $3
            }'
        done
    done
done
