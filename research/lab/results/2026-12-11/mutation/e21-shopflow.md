## e21 mutation lab: shopflow

Target code: 226 statement lines in 21 functions; 444 mutants.

Code model: 3345 CPG nodes, 44 log templates, 20 FLOW methods, 27 resolved internal calls, 12 FSMs with transitions (largest 259 transitions); call-site FSMs: {':<module>.Catalog.check_items': 31, ':<module>.Catalog.total': 13, ':<module>.Gateway.handle': 1, ':<module>.Gateway.place_order': 65, ':<module>.Gateway.quote': 35, ':<module>.Gateway.refund_order': 19, ':<module>.Inventory.release': 1, ':<module>.Inventory.reserve': 14, ':<module>.Payments.authorize': 10, ':<module>.Payments.charge': 32, ':<module>.Payments.refund': 2, ':<module>.Shipping.quote': 6, 'build_seconds': 0.0}.

Healthy run vs team FSM: 8/70 requests fully accepted; 385/442 log records matched to a CPG log site (367 to exactly one).

### Visibility of faults in logs

| group | visible | silent, not executed | silent, wrong output | silent, same output | crash/timeout |
|---|---|---|---|---|---|
| all | 380 | 0 | 26 | 38 | 0 |
| cohort=log | 97 | 0 | 0 | 0 | 0 |
| cohort=main | 283 | 0 | 26 | 38 | 0 |
| op=ARITH | 8 | 0 | 8 | 2 | 0 |
| op=BOOL_OP | 4 | 0 | 0 | 0 | 0 |
| op=CMP_OP | 17 | 0 | 0 | 5 | 0 |
| op=CONST_OFF1 | 4 | 0 | 12 | 22 | 0 |
| op=EARLY_RETURN | 106 | 0 | 0 | 0 | 0 |
| op=LOG_REMOVE | 42 | 0 | 0 | 0 | 0 |
| op=NEG_COND | 24 | 0 | 2 | 0 | 0 |
| op=REMOVE_CALL | 10 | 0 | 0 | 0 | 0 |
| op=REMOVE_RAISE | 12 | 0 | 0 | 0 | 0 |
| op=RETRY_LIMIT | 14 | 0 | 0 | 2 | 0 |
| op=SWALLOW_EXC | 11 | 0 | 0 | 0 | 0 |
| op=VAR_REPLACE | 128 | 0 | 4 | 7 | 0 |

### Cohort `main` (283 log-visible mutants), mean [95% bootstrap CI]

| method | detected | fn Top-1 | fn Top-3 | fn Top-5 | fn mean rank | line Top-5 | wasted lines | EXAM |
|---|---|---|---|---|---|---|---|---|
| M0_random | 1.00 [1.00, 1.00] | 0.060 [0.035, 0.088] | 0.191 [0.148, 0.237] | 0.332 [0.276, 0.385] | 8.78 [8.17, 9.39] | 0.018 [0.004, 0.035] | 111.3 [103.6, 119.1] | 0.497 [0.464, 0.532] |
| M1_text_bag | 0.97 [0.95, 0.99] | 0.401 [0.348, 0.458] | 0.622 [0.567, 0.676] | 0.701 [0.650, 0.753] | 4.93 [4.34, 5.54] | 0.102 [0.071, 0.138] | 67.1 [60.0, 74.4] | 0.301 [0.269, 0.334] |
| M1s_text_seq | 1.00 [1.00, 1.00] | 0.491 [0.435, 0.551] | 0.747 [0.697, 0.797] | 0.816 [0.770, 0.859] | 3.64 [3.14, 4.17] | 0.360 [0.307, 0.417] | 36.4 [30.6, 43.2] | 0.165 [0.139, 0.193] |
| M2_fsm | 1.00 [1.00, 1.00] | 0.516 [0.456, 0.572] | 0.834 [0.788, 0.876] | 0.922 [0.887, 0.951] | 2.69 [2.29, 3.14] | 0.516 [0.463, 0.572] | 22.1 [16.6, 27.8] | 0.102 [0.078, 0.128] |
| M2c_fsm_ctx | 1.00 [1.00, 1.00] | 0.502 [0.442, 0.558] | 0.834 [0.792, 0.876] | 0.922 [0.890, 0.954] | 2.69 [2.29, 3.11] | 0.512 [0.452, 0.569] | 22.1 [16.9, 27.6] | 0.102 [0.080, 0.128] |
| M2f_flow | 1.00 [1.00, 1.00] | 0.541 [0.484, 0.597] | 0.855 [0.816, 0.894] | 0.926 [0.894, 0.954] | 2.70 [2.27, 3.13] | 0.555 [0.495, 0.615] | 22.3 [17.3, 28.4] | 0.103 [0.080, 0.128] |
| M3_fsm_perm | 0.99 [0.97, 1.00] | 0.517 [0.457, 0.574] | 0.832 [0.789, 0.874] | 0.916 [0.884, 0.944] | 2.73 [2.37, 3.13] | 0.527 [0.467, 0.584] | 21.5 [16.6, 26.9] | 0.100 [0.078, 0.122] |
| M3b_site_perm | 1.00 [1.00, 1.00] | 0.074 [0.046, 0.106] | 0.284 [0.233, 0.336] | 0.346 [0.295, 0.399] | 9.14 [8.48, 9.80] | 0.081 [0.049, 0.113] | 85.4 [78.7, 92.4] | 0.382 [0.352, 0.413] |
| M4_sbfl | 1.00 [1.00, 1.00] | 0.607 [0.561, 0.652] | 0.910 [0.879, 0.941] | 0.952 [0.927, 0.974] | 2.08 [1.79, 2.41] | 0.745 [0.702, 0.787] | 8.3 [5.9, 11.3] | 0.041 [0.030, 0.054] |

Paired differences (A - B):

| A - B | fn Top-1 | fn Top-5 | EXAM |
|---|---|---|---|
| M2_fsm - M1s_text_seq | 0.025 [-0.032, 0.078] | 0.107 [0.066, 0.148] | -0.063 [-0.093, -0.033] |
| M2f_flow - M1s_text_seq | 0.049 [0.000, 0.099] | 0.110 [0.071, 0.150] | -0.062 [-0.093, -0.033] |
| M2_fsm - M2f_flow | -0.025 [-0.042, -0.011] | -0.004 [-0.011, 0.000] | -0.001 [-0.005, 0.003] |
| M2_fsm - M3_fsm_perm | -0.001 [-0.028, 0.027] | 0.007 [-0.006, 0.020] | 0.003 [-0.002, 0.007] |
| M2f_flow - M3b_site_perm | 0.466 [0.406, 0.523] | 0.580 [0.523, 0.635] | -0.279 [-0.309, -0.248] |
| M2c_fsm_ctx - M2_fsm | -0.014 [-0.028, -0.004] | 0.000 [0.000, 0.000] | 0.000 [-0.000, 0.001] |
| M1s_text_seq - M1_text_bag | 0.090 [0.003, 0.182] | 0.115 [0.049, 0.178] | -0.136 [-0.175, -0.097] |
| M4_sbfl - M2_fsm | 0.091 [0.020, 0.166] | 0.029 [-0.004, 0.064] | -0.061 [-0.086, -0.038] |

Per operator: fn Top-1 / EXAM

| operator | n | M0_random | M1_text_bag | M1s_text_seq | M2_fsm | M2c_fsm_ctx | M2f_flow | M3_fsm_perm | M3b_site_perm | M4_sbfl |
|---|---|---|---|---|---|---|---|---|---|---|
| ARITH | 8 | 0.00 / 0.60 | 0.38 / 0.22 | 0.88 / 0.04 | 0.50 / 0.32 | 0.50 / 0.31 | 0.62 / 0.31 | 0.39 / 0.32 | 0.12 / 0.55 | 0.75 / 0.06 |
| BOOL_OP | 4 | 0.00 / 0.65 | 0.00 / 0.47 | 0.75 / 0.02 | 0.75 / 0.01 | 0.75 / 0.01 | 0.75 / 0.01 | 0.75 / 0.01 | 0.00 / 0.15 | 0.33 / 0.06 |
| CMP_OP | 17 | 0.06 / 0.51 | 0.29 / 0.33 | 0.82 / 0.02 | 0.94 / 0.01 | 0.94 / 0.01 | 0.94 / 0.01 | 0.94 / 0.01 | 0.06 / 0.35 | 0.69 / 0.05 |
| CONST_OFF1 | 4 | 0.00 / 0.28 | 0.05 / 0.50 | 1.00 / 0.04 | 0.50 / 0.19 | 0.50 / 0.19 | 0.50 / 0.19 | 0.02 / 0.27 | 0.00 / 0.48 | 1.00 / 0.01 |
| EARLY_RETURN | 62 | 0.05 / 0.50 | 0.60 / 0.23 | 0.10 / 0.29 | 0.44 / 0.10 | 0.42 / 0.10 | 0.44 / 0.11 | 0.42 / 0.10 | 0.10 / 0.39 | 0.59 / 0.03 |
| NEG_COND | 24 | 0.12 / 0.48 | 0.33 / 0.31 | 0.83 / 0.02 | 0.88 / 0.01 | 0.88 / 0.01 | 0.88 / 0.01 | 0.88 / 0.01 | 0.04 / 0.35 | 0.66 / 0.01 |
| REMOVE_CALL | 10 | 0.00 / 0.61 | 0.50 / 0.24 | 0.70 / 0.05 | 0.30 / 0.03 | 0.30 / 0.03 | 0.30 / 0.03 | 0.30 / 0.03 | 0.10 / 0.41 | 0.48 / 0.05 |
| REMOVE_RAISE | 12 | 0.00 / 0.47 | 0.00 / 0.46 | 0.58 / 0.04 | 0.50 / 0.04 | 0.50 / 0.04 | 0.50 / 0.04 | 0.50 / 0.04 | 0.00 / 0.38 | 0.96 / 0.01 |
| RETRY_LIMIT | 14 | 0.00 / 0.39 | 0.57 / 0.28 | 0.71 / 0.21 | 0.50 / 0.43 | 0.50 / 0.43 | 0.71 / 0.42 | 0.71 / 0.37 | 0.29 / 0.54 | 0.57 / 0.24 |
| VAR_REPLACE | 128 | 0.08 / 0.50 | 0.37 / 0.32 | 0.48 / 0.19 | 0.45 / 0.10 | 0.42 / 0.10 | 0.47 / 0.10 | 0.45 / 0.09 | 0.05 / 0.36 | 0.56 / 0.03 |

### Cohort `log` (97 log-visible mutants), mean [95% bootstrap CI]

| method | detected | fn Top-1 | fn Top-3 | fn Top-5 | fn mean rank | line Top-5 | wasted lines | EXAM |
|---|---|---|---|---|---|---|---|---|
| M0_random | 1.00 [1.00, 1.00] | 0.082 [0.031, 0.144] | 0.216 [0.144, 0.309] | 0.381 [0.289, 0.485] | 7.20 [6.31, 8.03] | 0.021 [0.000, 0.052] | 116.5 [104.1, 129.3] | 0.520 [0.463, 0.577] |
| M1_text_bag | 1.00 [1.00, 1.00] | 0.897 [0.835, 0.948] | 0.979 [0.948, 1.000] | 0.979 [0.948, 1.000] | 1.21 [1.06, 1.40] | 0.852 [0.782, 0.912] | 6.2 [2.9, 10.2] | 0.032 [0.018, 0.050] |
| M1s_text_seq | 1.00 [1.00, 1.00] | 0.454 [0.351, 0.557] | 0.918 [0.857, 0.969] | 0.991 [0.974, 1.000] | 2.01 [1.75, 2.31] | 0.165 [0.093, 0.237] | 37.4 [30.2, 44.9] | 0.170 [0.139, 0.203] |
| M2_fsm | 1.00 [1.00, 1.00] | 0.773 [0.691, 0.856] | 0.969 [0.928, 1.000] | 0.990 [0.969, 1.000] | 1.40 [1.23, 1.62] | 0.062 [0.021, 0.113] | 83.9 [75.5, 92.5] | 0.376 [0.338, 0.412] |
| M2c_fsm_ctx | 1.00 [1.00, 1.00] | 0.804 [0.722, 0.876] | 0.969 [0.928, 1.000] | 0.990 [0.969, 1.000] | 1.34 [1.19, 1.55] | 0.062 [0.021, 0.113] | 83.9 [75.6, 92.5] | 0.376 [0.338, 0.413] |
| M2f_flow | 1.00 [1.00, 1.00] | 0.773 [0.691, 0.856] | 0.969 [0.928, 1.000] | 0.990 [0.969, 1.000] | 1.40 [1.23, 1.62] | 0.062 [0.021, 0.113] | 75.3 [67.4, 83.8] | 0.338 [0.301, 0.374] |
| M3_fsm_perm | 1.00 [1.00, 1.00] | 0.804 [0.722, 0.876] | 0.969 [0.938, 1.000] | 0.969 [0.928, 1.000] | 1.38 [1.18, 1.62] | 0.062 [0.021, 0.113] | 66.9 [58.8, 75.5] | 0.300 [0.261, 0.340] |
| M3b_site_perm | 1.00 [1.00, 1.00] | 0.180 [0.108, 0.258] | 0.327 [0.235, 0.419] | 0.362 [0.273, 0.457] | 8.97 [7.79, 10.10] | 0.041 [0.010, 0.082] | 136.3 [127.6, 144.7] | 0.608 [0.567, 0.645] |
| M4_sbfl | 1.00 [1.00, 1.00] | 0.781 [0.725, 0.833] | 0.997 [0.992, 1.000] | 1.000 [1.000, 1.000] | 1.27 [1.20, 1.35] | 0.942 [0.914, 0.965] | 1.2 [1.0, 1.5] | 0.010 [0.009, 0.011] |

Paired differences (A - B):

| A - B | fn Top-1 | fn Top-5 | EXAM |
|---|---|---|---|
| M2_fsm - M1s_text_seq | 0.320 [0.216, 0.423] | -0.002 [-0.031, 0.026] | 0.206 [0.153, 0.256] |
| M2f_flow - M1s_text_seq | 0.320 [0.216, 0.423] | -0.002 [-0.031, 0.024] | 0.168 [0.119, 0.221] |
| M2_fsm - M2f_flow | 0.000 [0.000, 0.000] | 0.000 [0.000, 0.000] | 0.038 [0.022, 0.054] |
| M2_fsm - M3_fsm_perm | -0.031 [-0.072, 0.000] | 0.021 [0.000, 0.052] | 0.075 [0.053, 0.099] |
| M2f_flow - M3b_site_perm | 0.593 [0.474, 0.706] | 0.628 [0.533, 0.719] | -0.270 [-0.317, -0.221] |
| M2c_fsm_ctx - M2_fsm | 0.031 [0.000, 0.072] | 0.000 [0.000, 0.000] | 0.000 [-0.000, 0.001] |
| M1s_text_seq - M1_text_bag | -0.443 [-0.546, -0.340] | 0.012 [-0.017, 0.045] | 0.138 [0.103, 0.174] |
| M4_sbfl - M2_fsm | 0.008 [-0.092, 0.117] | 0.010 [0.000, 0.031] | -0.366 [-0.403, -0.328] |

Per operator: fn Top-1 / EXAM

| operator | n | M0_random | M1_text_bag | M1s_text_seq | M2_fsm | M2c_fsm_ctx | M2f_flow | M3_fsm_perm | M3b_site_perm | M4_sbfl |
|---|---|---|---|---|---|---|---|---|---|---|
| EARLY_RETURN | 44 | 0.11 / 0.48 | 0.77 / 0.06 | 0.43 / 0.20 | 0.82 / 0.34 | 0.84 / 0.34 | 0.82 / 0.30 | 0.84 / 0.26 | 0.18 / 0.58 | 0.80 / 0.01 |
| LOG_REMOVE | 42 | 0.05 / 0.58 | 1.00 / 0.00 | 0.48 / 0.16 | 0.79 / 0.32 | 0.81 / 0.32 | 0.79 / 0.28 | 0.81 / 0.24 | 0.14 / 0.61 | 0.76 / 0.01 |
| SWALLOW_EXC | 11 | 0.09 / 0.44 | 1.00 / 0.03 | 0.45 / 0.11 | 0.55 / 0.74 | 0.64 / 0.74 | 0.55 / 0.70 | 0.64 / 0.71 | 0.32 / 0.70 | 0.76 / 0.01 |

Healthy-run statement coverage: 201/226. Visible mutants flagged by the team FSM alone (some faulty request not accepted while its healthy run is accepted): 55/380. Run time: 12.6 s (setup and all program runs: 8.7 s); localization seconds per method: {'M0_random': 0.04, 'M1_text_bag': 0.66, 'M1s_text_seq': 0.28, 'M4_sbfl': 0.3, 'M2f_flow': 0.45, 'M2_fsm': 0.52, 'M3_fsm_perm': 0.4, 'M3b_site_perm': 0.32, 'M2c_fsm_ctx': 0.51}.

### Team FSM vs healthy run: causes

Healthy requests fully accepted: 8/70 with the team template matcher, 22/70 with the true log site of each record (oracle). Requests rejected with oracle sites have an FSM structure cause; requests accepted only with oracle sites have a template cause.

| cause | rejected requests | records | minimal example |
|---|---|---|---|
| raise_falls_through_cross_method | 31 | 0 | r004: after line 61 'cart is empty' the FSM allows lines ['67', '70', '72'], observed line 234 'order rejected: invalid cart'<br>r005: after line 67 'unknown item in cart' the FSM allows lines ['67', '70', '72'], observed line 234 'order rejected: invalid cart' |
| handler_only_from_try_end | 17 | 0 | r010: after line 148 'charging primary provider' the FSM allows lines ['151'], observed line 154 'primary provider error attempt 1'<br>r011: after line 148 'charging primary provider' the FSM allows lines ['151'], observed line 154 'primary provider error attempt 1' |
| template:format_arg_template | 14 | 0 | r000: first wrong record line 87 'cart total 6'<br>r001: first wrong record line 87 'cart total 68' |
| unmatched:format_arg_template | 0 | 57 | line 87: message 'cart total 6', CPG template 'coupon applied <*> coupon below minimum coupon not recognized <*>'<br>line 87: message 'cart total 68', CPG template 'coupon applied <*> coupon below minimum coupon not recognized <*>' |
| ambiguous:duplicate_template(format_arg_template at line 154) | 0 | 18 | line 151: message 'primary charge succeeded' also matches line(s) ['154'] with template ['primary charge succeeded <*>'] |
