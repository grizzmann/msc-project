# Stress-test analysis

Scripts behind the `Stress_*`, `SharedCarrier_*`, `Harsh_*` and `Timing_LowLow`
results. Run `aggregate_runs.py` on the result directories first; it writes the
per-run handover records that `timing_handovers.py` reads.

```sh
R=simulations/results; S=analysis/stress
python3 $S/group_stats.py $R group.json 'SharedCarrier_*'   # delivery, delay per UE group
python3 $S/gnb_report.py  $R gnb.json   'SharedCarrier_*'   # the same per gNodeB
python3 $S/sinr_all.py    $R sinr.json  'SharedCarrier_*'   # SINR, coverage gaps

python3 $S/cross_slice_paired.py group.json SharedCarrier_  # cross- and same-slice paired tests
python3 $S/cross_slice_extras.py group.json gnb.json sinr.json SharedCarrier_
python3 $S/gnb_summary.py gnb.json SharedCarrier_
python3 $S/sinr_summary.py sinr.json SharedCarrier_
python3 $S/isolation_compare.py stress_group.json Stress_ group.json SharedCarrier_   # the cross-slice effect of two setups
python3 $S/timing_handovers.py $R                           # tower-to-satellite outcomes per start delay
python3 $S/light_compare.py $R/stress_analysis              # light baseline: separated vs shared, needs light_* and sharedlight_* JSON files
```

The default config is `Stress_*`, and repetitions are paired: same seed and same
positions across scenarios. The +-1 point equivalence margin of
`cross_slice_paired.py` is this study's choice and has to be stated with it.
`tests/validate_topology.py` overwrites `<run>.handovers.csv` with a shorter
version: rerun `handover_records.py` on those runs before using the records.
