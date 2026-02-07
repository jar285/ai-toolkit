# Free-Threaded Python — PEP 703 Implementation Status

**Confidence:** 0.92
**Tags:** python, gil, free-threaded, pep-703, concurrency
**Freshness:** fresh

## Summary

PEP 703 proposes making the Global Interpreter Lock (GIL) optional in CPython. The experimental free-threaded build allows true multi-threaded parallelism. As of Python 3.13, this is available as an opt-in build flag. Performance benefits are significant for CPU-bound multi-threaded workloads.
