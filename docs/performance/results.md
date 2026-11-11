# Measured HTTP results - 27 October 2026

Latency is in milliseconds. Counts/rates include warmup; ramped averages cover ramp, hold and ramp-down. User counts are not inferred from rates. All experiments, including failures, are retained. Raw k6 threshold booleans mark violations, so interpret values/counts and terminal outcomes carefully.

| Raw report | Requests | Average req/s | p50 ms | p95 ms | p99 ms | HTTP failures | Dropped iterations |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| [direct-gzip-500.json](direct-gzip-500.json) | 1,820 | 116.2 | 1657.03 | 2073.83 | 2605.41 | 0.00% | 5,681 |
| [cached-gzip-500.json](cached-gzip-500.json) | 7,502 | 497.5 | 1.22 | 5.42 | 31.50 | 0.00% | 0 |
| [final-cached-500.json](final-cached-500.json) | 7,502 | 495.2 | 1.20 | 14.69 | 72.78 | 0.00% | 0 |
| [cached-gzip-2000.json](cached-gzip-2000.json) | 20,599 | 1010.7 | 283.96 | 513.56 | 1500.53 | 10.56% | 19,416 |
| [cached-ramp-2000.json](cached-ramp-2000.json) | 60,375 | 1508.8 | 0.56 | 2.15 | 4.40 | 0.00% | 0 |
| [final-cached-ramp-2000.json](final-cached-ramp-2000.json) | 56,264 | 1403.9 | 0.86 | 198.79 | 308.84 | 0.00% | 4,111 |
| [final-cached-1000.json](final-cached-1000.json) | 70,375 | 879.4 | 0.70 | 11.83 | 25.94 | 0.00% | 0 |
| [user-mix-smoke.json](user-mix-smoke.json) | 174 | 11.4 | 2.79 | 33.75 | 40.64 | 0.00% | 0 |

Direct/final 500 comparisons: same document/gzip, scheduled 500/s, 15 seconds, 100 preallocated VUs and 200 maximum. Dropped iterations are unsent work. Zero HTTP failures alone does not certify the requested rate. The final 1,000/s profile held the target for 60 seconds after a 15-second ramp, followed by a five-second ramp-down; its ~879/s mean is not the hold rate. Final 2,000/s failed delivery despite zero HTTP failures. The three-VU four-page mix is a functional smoke test, not a capacity claim.
