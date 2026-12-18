# Reproducing the MSFragger reference calls

The historical Küster v3 checkout is 557ca87. For the corrected analysis, use the parser on main and a new output directory per archive and analyzer. Python 3.12 was used. The tests run without a cluster or external packages.

```sh
python3 -m unittest discover -s tests
python3 -I tools/tabb_pepxml.py search.zip results --procs 4
python3 -I tools/verify_pepxml.py legacy/summary.tsv results/summary.tsv > comparison.tsv
```

The parser expects MSFragger top-1 pepXML, unique scans per input, flat ZIP members and a target-decoy database with the prefix `rev_`. Check the search settings before use. For mixed archives select FT members with `--only='-FT\.pepXML$' --strip=-FT` and use a separate output directory and explicit member selection for IT. Keep the analyzer and archive as part of the key when joining to spectra. Never count an FT-only search against a mixed run's entire MS2 count.

At each distinct expectation score, include all hits tied at that score before computing the cumulative decoy/target ratio. Take the reverse cumulative minimum and retain targets at q ≤ 0.01. No pseudocount is added. A member without observed decoys gets no accepted calls and q=1 as a sentinel. Inspect the decoys column and distinguish absence of calibration from poor sample quality. If the entire selection lacks decoys, the CLI stops. This is a conservative reporting rule, not a guarantee of calibrated FDR in very small searches.

The orchestration examples in config.yaml describe the original cluster. Replace the paths, launcher and hosts before use elsewhere. They are unnecessary for the parser and tests. The December 2026 QC and PSM preregistrations are preserved on the prereg/qc-validation, prereg/psm-v2 and w1216-psm-v2 branches. For the distinct tag-accuracy and DirecTag timing workflows see [FASTag bench](https://github.com/okohlbacher/FASTag/tree/7549a845/bench). The main FASTag repository and this harness are separate projects.

For the December 18 analysis export, run `python3 -I tools/check_publication.py /path/to/tables` with Python 3.10 or later. This checks the 5,035 input records, changes in accepted scans, join counts and rank correlations for the public and extended cohorts. The check uses the exported tables and does not rerun searches or assess peptide correctness.
