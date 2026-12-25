# Task K public reproduction report

Two independent clean extracts of public commit `dff9ce532dbb1033aaff63a0d923343de46a7490` completed the synthetic LibreOffice run, CSV-only paper-statistics rebuild, and public audit. All six commands returned 0; canonical stdout/stderr JSON was byte-identical.

| Clean directory | elapsed seconds | normalized output SHA-256 |
|---|---:|---|
| 1 | 79.228 | `b35d792ec623c7d4a0d79c9c443eb5853f5eea4ab7aa249a1d1c1831b5c8dacb` |
| 2 | 68.598 | `b35d792ec623c7d4a0d79c9c443eb5853f5eea4ab7aa249a1d1c1831b5c8dacb` |

Statistics rebuilt from per-slot CSV: OpenAI Strict 217/264, FloatTol 226/264, K−U 12.1795pp, exact p=0.078125, C/U disagreement 25/66 = 37.88%; old-eight common paired 141/146 Gemini vs 124/146 OpenAI with 12.1354pp, exact p=0.015625 and 15/17 = 88.24% non-computation contribution; H 189/198 to 143/198 (-23.0769pp, exact p=0.0048828125); K 469 locks, 458 readable and tiers [413, 401, 401, 401, 401] with pure dynamic additions 0.

The synthetic run used isolated LibreOffice 7.3.7.2 for 256 counterfactual recalculations across 64 workbook/layout/arm scenarios. The final test invocation from the filesystem root and from `TEMP` each returned 0; no `.xlsx` files remain in the task directory.

Model calls: 0. Approval: false. Public release and external model input: hold.
