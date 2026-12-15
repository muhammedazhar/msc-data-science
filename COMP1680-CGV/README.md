# COMP1680 - Clouds, Grids and Virtualisation

Lab exercises and coursework for the Clouds, Grids and Virtualisation module of the MSc Data Science at the University of Greenwich. The code is in C, with OpenMP for shared-memory parallelism.

## Coursework

The coursework has two parts. Both are written up in [Coursework/Reports/Report.pdf](Coursework/Reports/Report.pdf).

1. A written comparison of cloud providers and an on-site HPC system for a small consultancy with multicore workloads, including costs over five years.
2. A Jacobi solver for heat conduction on a 2D grid, built in three steps.

| Step | Source | What it does |
| --- | --- | --- |
| 1 | `jacobi2d-Step1.c` | Sequential solver with the coursework's boundary temperatures, timed at `-O0` to `-O3` |
| 2 | `jacobi2d-Step2.c` | OpenMP version, checked on a 20 by 20 grid with 1, 2, 4 and 8 threads |
| 3 | `jacobi2d-Step3.c` | The OpenMP solver run through SLURM on the University HPC system for grids of 150, 200 and 250 |

The files are in [Coursework/Solutions](Coursework/Solutions). Each step has a `.sh` script that compiles and runs it, and a `.txt` file holding the output of the original run.

### Running it

The solver takes the number of rows, the number of columns and the convergence tolerance.

```bash
cd Coursework/Solutions
gcc -std=c99 -fopenmp -O2 jacobi2d-Step2.c -o jacobi2d-Step2 -lm
OMP_NUM_THREADS=4 ./jacobi2d-Step2 20 20 0.0001
```

On macOS, install GCC with Homebrew first. [Coursework/Docs/GUIDE.md](Coursework/Docs/GUIDE.md) has the steps.

### Correction to the submitted code

The submitted versions of Steps 2 and 3 used the `nowait` clause on three loops. That caused a data race, so the number of iterations changed with the thread count. The original output in `jacobi2d-Step2.txt` shows it: 752, 754, 740 and 736 iterations for the same 20 by 20 problem.

The clauses were removed in December 2026. The solver now gives the same result at every thread count.

| Grid | Iterations at 1, 2, 4 and 8 threads |
| --- | --- |
| 20 by 20 | 752 |
| 150 by 150 | 20,763 |
| 200 by 200 | 32,108 |
| 250 by 250 | 44,398 |

`verify-threads.sh` repeats this check. It runs the solver at each thread count and compares the output.

```bash
cd Coursework/Solutions
./verify-threads.sh
```

The `.txt` logs and the timing tables in the report come from the submitted version, measured on the University HPC system. The report explains the fault in its section "Correction of a Data Race".

The corrected code was timed in December 2026 on a different machine with four cores, so the table stops at four threads. Each time is the best of three runs at `-O2`. These times should not be compared with the HPC timings in the report.

| Grid | 1 thread | 2 threads | 4 threads | Speedup at 4 threads |
| --- | ---: | ---: | ---: | ---: |
| 150 by 150 | 0.921 s | 0.494 s | 0.322 s | 2.86 |
| 200 by 200 | 2.605 s | 1.424 s | 0.876 s | 2.97 |
| 250 by 250 | 5.623 s | 3.031 s | 1.676 s | 3.36 |

[timings-corrected.txt](Coursework/Solutions/timings-corrected.txt) has all four optimisation levels, and `time-corrected.sh` repeats the measurement.

```bash
cd Coursework/Solutions
./time-corrected.sh > timings-corrected.txt
```

## Weekly labs

| Week | Contents |
| --- | --- |
| 1 | First C programs: a number guessing game |
| 2 | Hello world, timing a program and summing integers |
| 3 | Command-line arguments, run as SLURM jobs |
| 5 | First OpenMP program |
| 6 | OpenMP loops: adding arrays, `omp for` and a critical section |
| 8 | 1D Jacobi solver, serial and OpenMP |
| 11 | 1D Gauss-Seidel solver, serial |
| 12 | SLURM script for the MPI tutorial. The MPI sources it compiles are not in this repository. |
