# Public reproduction

From the public snapshot root, with Python 3, openpyxl, numpy, and LibreOffice 7.3.7.2 installed:

```sh
python3 -B stage2_v37_final_experimental_review/08_taskK_third_party_repro/public_repro_kit/run_synthetic_e2e.py > synthetic_e2e_results.json
python3 -B stage2_v37_final_experimental_review/08_taskK_third_party_repro/public_repro_kit/rebuild_paper_stats_from_public.py . > paper_stats.json
python3 -B stage2_v36_core_science_review/audit_stage2_v36_review.py
```

No model API is called. The synthetic run creates and deletes temporary workbooks. The public statistic summary reads only the public snapshot.
