#!/usr/bin/env bash
# rtl.sh DIR [NAME] [PERIOD_PS]: DIR/NAME_allo.py -> DIR/NAME.v, a pipelined module (Allo -> xlscc -> XLS).
set -euo pipefail
cd "$1"; n="${2:-unit}"; period="${3:-1000}"
python3 "${n}_allo.py"
xlscc "${n}_xls/test_block.cpp" --top="$n" --include_dirs="$XLSCC_INCLUDE_DIRS" --defines="$XLSCC_DEFINES" --out="$n.ir"
top="$(sed -n 's/^top fn \([^(]*\)(.*/\1/p' "$n.ir")"  # xlscc mangles the name
opt_main "$n.ir" --top="$top" > "$n.opt.ir"
codegen_main "$n.opt.ir" --top="$top" --generator=pipeline --delay_model=asap7 --clock_period_ps="$period" \
  --use_system_verilog=false --module_name="$n" --output_verilog_path="$n.v" --output_signature_path="$n.sig.textproto"
grep -m1 latency "$n.sig.textproto"
