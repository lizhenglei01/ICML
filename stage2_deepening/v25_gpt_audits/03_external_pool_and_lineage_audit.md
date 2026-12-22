# Offline audit: external pool, lineage, and denominator checks

Scope: read-only inspection of frozen manifests, R1C1 matrix, six-industry freeze/evidence package, and historical experiment artifacts. No model invocation, workbook mutation, or push was performed. This report distinguishes what the frozen records establish from what they do not establish.

## External pool identity and pair counts

The 435 comparisons in `v25_external_30_pool/r1c1_matrix_30.json` are exactly the complete graph over 30 workbook entries (18 prior entries + 12 harvested entries), since 30×29/2 = 435. They are not 30 independently verified enterprises. The manifest itself records 8 distinct new real-company families, 1 duplicate real-company family, and 2 teaching/unverified entries; the accompanying report also identifies TCS duplication and classifies BOBWEIR and the generic EV waterfall as teaching/benchmark cases. Thus “30” is an entry count, not a clean 30-enterprise pool.

| Partition | Families/entries | Pair count | Audit interpretation |
|---|---:|---:|---|
| Frozen external entries | 30 | 435 | Reproduced manifest/matrix scope, includes duplicates and teaching/unverified files |
| Clean external families requested | 26 | 325 | 26×25/2; not the matrix's 30-entry result |
| External + historical families requested | 37 | 666 | 37×36/2, with 11 historical families |

The frozen artifact does not provide a curated 26-family key list or a 37-family matrix; therefore their Jaccard summaries cannot be reported as independently recomputed results from the existing 30-entry matrix. The matrix contains template sets only for its 30 entries, and the 11 historical families are separately represented in the older manifest. Treating the 435-entry matrix as proof of the 325/666 summaries would be a denominator error. The old manifest records 18 counted external families and 11 historical families (351 comparisons for the 18-family pool), not a clean 26-family partition.

## 30 workbook entry classification

The 12 new entries are classified from the freeze report, with issuer/company specificity kept separate from provenance as a real company model. “Public financial research” means a company-specific analyst/valuation workbook, not an issuer-authored operating model.

### Real enterprise / transaction models

- 18 legacy frozen entries: the old manifest is required for the exact filenames and labels; it identifies the 18 external families but its aggregate label alone is insufficient to assert every workbook is issuer-authored. This audit retains the manifest family identities and does not upgrade provenance.
- New company-specific research/valuation files: `TCS_Equity_Research_DCF_Model.xlsx`, `NKE_3statement_DCF.xlsx`, `MOWI.OL_model.xlsx`, `HD_financials.xlsx`, `CGPower_Research_Model.xlsx`, `weg-research.xlsx`, and `Amazon_DCF.xlsx` (7 distinct issuer families after deduplicating the second TCS file).

### Public financial research

- `Financial-Analysis_Dell-MSFT_V1.xlsx`: company-specific educational valuation/research workbook; it is not issuer-authored.
- `DCF_Model.xlsx`: company/issuer is not verified by the freeze report; keep as unverified research until provenance is established.

### Teaching / template

- `BOBWEIR_Model.xlsx` (benchmark/teaching case).
- `EV_Recovery_Waterfall_Model.xlsx` (generic transaction teaching model).
- `TCS-Data-Sheet-Q2FY26.xlsx` is a duplicate TCS family entry, not an additional enterprise. The manifest has two further teaching/unverified classifications; do not count those toward enterprise independence.

The matrix reports max new-involving R1C1 Jaccard 0.0668693 and no pairs ≥0.8 for its 30-entry scope. That is a formula-template similarity result only, not evidence of distinct ownership, industry, or economic lineage. Four replacement candidates remain outstanding per the freeze report, so the requested 26 clean independent enterprise-family scope is not closed by these files.

## Six new industries versus two development industries

The six new frozen families have distinct business contexts and target coordinates. Their frozen targets/upstream coordinates are: semiconductor `semiconducto_13!W3` ← `semiconducto_1!W4`; renewable `renewable_wi_15!T8` ← `renewable_wi_1!T4`; aviation `commercial_a_13!P6` ← `commercial_a_1!P5`; chemical `specialty_ch_16!N11` ← `specialty_ch_1!N4`; hospital `regional_hos_13!N6` ← `regional_hos_1!N4`; water `municipal_wa_13!M13` ← `municipal_wa_1!M5`. Each includes 24 protected manual forecast exceptions. The archived development families are maritime container shipping and cold-chain biologics logistics.

There is a shared experimental approval/evidence skeleton across all eight: protected forecast exceptions, one target formula, an upstream input dependency, healthy/error paired artifacts, and the same four carrier/placement arms. This is a shared test harness, not proof that operational approval graphs are identical. Across the six new DAGs, the freeze manifest reports distinct target coordinates and at least one difference in sheet/formula counts for every family pair; all 28 R1C1 similarities are below 0.451. The manifest does not certify a shared business approval key or exception layout; those should be described as industry-specific implementations of the common harness. The two archived development industries share the same experimental protocol but their mechanism/approval lineage should remain distinct from the six new families absent per-cell graph evidence. Therefore no claim of common business approval keys is made here.

### Exact per-industry strict-pass count check

Counts below transcribe the retained 6-industry summary and 8-industry main table; denominators are the actual independent slot counts. Each cell is strict pass / n.

| Industry | Central cell | Dispersed cell | Dispersed comment | Central comment |
|---|---:|---:|---:|---:|
| Maritime container shipping | 6/6 | 2/6 | 4/6 | 0/6 |
| Cold-chain biologics logistics | 6/6 | 4/6 | 0/6 | 0/6 |
| Commercial aviation MRO leasing | 2/2 | 0/2 | 0/2 | 0/2 |
| Municipal water utility concessions | 1/2 | 0/2 | 0/2 | 0/2 |
| Regional hospital outpatient network | 1/2 | 2/2 | 0/2 | 0/2 |
| Renewable wind project finance | 0/2 | 0/2 | 0/2 | 0/2 |
| Semiconductor wafer foundry | 2/2 | 0/2 | 0/2 | 0/2 |
| Specialty chemical batch manufacturing | 2/2 | 1/2 | 0/2 | 0/2 |
| **Six new, pooled** | **8/12** | **3/12** | **0/12** | **0/12** |
| **Eight-industry pooled** | **20/24** | **9/24** | **4/24** | **0/24** |
| **Eight-industry equal-weight mean** | **66.7%** | **41.7%** | **8.3%** | **0%** |

Equal-weight means use the eight per-industry rates (not pooled slot denominators): central-cell 66.7%, dispersed-cell 41.7%, dispersed-comment 8.3%, central-comment 0%. The published factorial pooled contrasts are slot-weighted and should not be confused with these means. In particular, the six-new per-industry equal-weight means are 50%, 25%, 0%, 0%; pooled 12-slot rates are 66.7%, 25%, 0%, 0%.

## Historical B-line cases and MIT partial-hardcode denominator

The requested 13 selected mis-edit examples must be paired against all same-class unmodified files in each of the 11 historical families. The available summaries/manifests do not expose a complete family × selected-case × eligible-control roster or counts, so a complete denominator and paired rate cannot be reconstructed from the aggregate claims alone. The 13 cases must not be treated as 13 independent families, and absent same-family intact controls, no lineage-adjusted prevalence claim is supported.

The MIT partial-hardcode claim remains strictly 7/12 only within the 12-family MIT mechanism-matched evaluation. It must not be merged with the separate mixed 15/15 synthetic set: different family composition and mechanism scope prevent that combined denominator from supporting an external prevalence estimate. This audit makes no such extrapolation.

## Audit disposition

The clean 26/37 Jaccard recomputations and complete 13-case control denominator remain unverified because source artifacts do not expose the required explicit family rosters/template sets. Conclusions above preserve the available frozen scope and flag that gap rather than infer missing partitions.
