## 1. Size rules from the tools

- [x] 1.1 Spec delta and tests first (each new test fails before the code)
- [x] 1.2 `total_mode` in `lockstep check maintainability` (ship got it in the first change)
- [x] 1.3 `max_file_bytes` + `file_mode`: refuse a production file the branch grew past one read
- [x] 1.4 `unused_mode`: refuse a top-level function or class nothing uses (new `ship_unused.py`)
- [x] 1.5 `size_estimate` layout rows, `estimate_ratio`, estimate sum and "plan a split" reports
- [x] 1.6 AES `lockstep.yaml` settings; layout rows; archive
