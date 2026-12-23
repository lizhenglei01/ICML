# Inputs!x − Inputs!y → Summary!B2

18 numeric cells, 16 distractors. Oracle coordinates are hidden from selectors.

- direct (B14 − B8) Calc!D2 =B2-C2 → =Calc!D2
- equiv (B5 − B14) Calc!D2 =-(C2-B2) → =Calc!D2
- local_constant (B16 − B9) Calc!D2 =B2-50 → =Calc!D2
- equal_decoy (B14 − B12) Calc!D2 =B2-Inputs!B17 → =Calc!D2
- mid_cap (B5 − B16) Calc!D2 =MIN(B2,220)-C2 → =Calc!D2
- mid_floor (B15 − B5) Calc!D2 =B2-MAX(C2,20) → =Calc!D2
- second_cap (B19 − B10) Calc!D2 =B2-MIN(C2,75) → =Calc!D2
- high_cap (B3 − B2) Calc!D2 =MIN(B2,1000000)-C2 → =Calc!D2
- branch (B15 − B3) Calc!D2 =IF(C2>250,B2,B2-C2) → =Calc!D2
- swapped (B11 − B15) Calc!D2 =C2-B2+140 → =Calc!D2
- summary_cap (B12 − B15) Calc!D2 =B2-C2 → =MIN(Calc!D2,72)
- reordered_floor (B18 − B16) Calc!D2 =-MAX(C2,45)+B2 → =Calc!D2