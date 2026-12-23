# tol_1e-10 · StaticStrict+Dual_CF

|System|Contrast|n|Δ|95% bootstrap|Exact p|Power|
|---|---|---:|---:|---|---|---|
|mock-gold|B_C_minus_K|3|0.0000|[0, 0]|1|insufficient (<6 discordant)|
|mock-gold|B_K_minus_U|3|0.0000|[0, 0]|1|insufficient (<6 discordant)|
|mock-gold|B_U_minus_H|3|0.0000|[0, 0]|1|insufficient (<6 discordant)|
|mock-gold|Astar_C_minus_K|3|0.0000|[0, 0]|1|insufficient (<6 discordant)|
|mock-gold|Astar_K_minus_U|3|0.0000|[0, 0]|1|insufficient (<6 discordant)|
|mock-gold|Astar_U_minus_H|3|0.0000|[0, 0]|1|insufficient (<6 discordant)|
|mock-gold|Δstructure = (K−U)B − (K−U)A*|3|0.0000|[0, 0]|N/A|insufficient|
|mock-gold|B_C_minus_U (primary)|3|0.0000|[0, 0]|1.0|insufficient|
|mock-noop|B_C_minus_K|3|0.0000|[0, 0]|1|insufficient (<6 discordant)|
|mock-noop|B_K_minus_U|3|0.0000|[0, 0]|1|insufficient (<6 discordant)|
|mock-noop|B_U_minus_H|3|-1.0000|[-1, -1]|0.25|insufficient (<6 discordant)|
|mock-noop|Astar_C_minus_K|3|0.0000|[0, 0]|1|insufficient (<6 discordant)|
|mock-noop|Astar_K_minus_U|3|0.0000|[0, 0]|1|insufficient (<6 discordant)|
|mock-noop|Astar_U_minus_H|3|-1.0000|[-1, -1]|0.25|insufficient (<6 discordant)|
|mock-noop|Δstructure = (K−U)B − (K−U)A*|3|0.0000|[0, 0]|N/A|insufficient|

10,000 family resamples. Secondary p values are unadjusted. Constant samples yield degenerate intervals. Δstructure is a difference of paired differences, not a binary McNemar endpoint.
