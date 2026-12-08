## 1. Tests first

- [x] 1.1 Hook tests: code write refused while a change lacks its record; openspec/Markdown writes allowed; decided record lets code through; warn and off modes
- [x] 1.2 Ordering tests: record after the first code commit is refused; record in the same or an earlier commit passes; record already on the default branch passes

## 2. Code

- [x] 2.1 `prior_art_timing.py`: `is_code`, `missing_records`, `order_refusal`
- [x] 2.2 Edit hook step for Edit/Write and shell writes, mode from `checks.prior-art`
- [x] 2.3 Ship runs `order_refusal` inside the prior-art gate after the record check passes

## 3. Records

- [ ] 3.1 `lockstep.yaml` layout row; archive the change
