# Benchmark results

Seconds per page, all samples are one page. Measured on 2026-12-02 on an Apple M2 Pro (16 GB) with the
synthetic samples in `tests/samples`. `rapidocr` and `ocria_nano`: best of 3 runs. `paddle_vl`: 1 run,
stopped before `informe.pdf` to free memory, and other work ran on the machine during part of it.
`ocria` is not included: it did not complete a page on this machine. Accuracy (CER) was not measured.

| File | `rapidocr` | `ocria_nano` | `paddle_vl` |
|---|---|---|---|
| contrato.pdf | 0.77 | 0.39 | 59.45 |
| contrato.png | 0.57 | 0.22 | 34.45 |
| en_blanco.png | 0.16 | 0.06 | 2.47 |
| escaneado.pdf | 0.76 | 0.39 | 90.62 |
| factura.png | 0.81 | 0.25 | 73.63 |
| formulas_graficos.png | 0.76 | 0.24 | 56.31 |
| informe.pdf | 1.16 | 0.45 | not finished |
| **median** | **0.76** | **0.25** | **57.88** (6 of 7) |

Commands: `python scripts/benchmark.py rapidocr ocria_nano --runs 3` and `python scripts/benchmark.py paddle_vl --runs 1`.
