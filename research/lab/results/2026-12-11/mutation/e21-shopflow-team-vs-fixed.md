## e21 mutation lab: shopflow

Target code: 226 statement lines in 21 functions; 444 mutants.

Mode `team`: 44 log templates, 12 FSMs (largest 259 transitions), call-site FSMs built in 0.0 s. Healthy run: 8/70 requests fully accepted; 385/442 log records matched to a CPG log site, 367 to exactly one; call-site-context FSM accepts 8/70.

Mode `fixed`: 44 log templates, 12 FSMs (largest 299 transitions), call-site FSMs built in 0.0 s. Healthy run: 70/70 requests fully accepted; 442/442 log records matched to a CPG log site, 442 to exactly one; call-site-context FSM accepts 35/70.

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
| M1u_text_unpaired | 0.99 [0.98, 1.00] | 0.163 [0.124, 0.205] | 0.288 [0.234, 0.340] | 0.398 [0.343, 0.452] | 8.21 [7.51, 8.92] | 0.106 [0.071, 0.142] | 103.2 [94.2, 112.5] | 0.461 [0.421, 0.498] |
| M4_sbfl | 1.00 [1.00, 1.00] | 0.607 [0.557, 0.653] | 0.910 [0.878, 0.940] | 0.952 [0.926, 0.975] | 2.08 [1.79, 2.42] | 0.745 [0.701, 0.787] | 8.3 [5.8, 11.2] | 0.041 [0.030, 0.055] |
| fixed:M2_fsm | 1.00 [1.00, 1.00] | 0.555 [0.498, 0.611] | 0.866 [0.827, 0.905] | 0.926 [0.894, 0.954] | 2.57 [2.16, 3.00] | 0.527 [0.466, 0.583] | 20.7 [15.7, 26.7] | 0.096 [0.074, 0.120] |
| fixed:M2c_fsm_ctx | 1.00 [1.00, 1.00] | 0.541 [0.481, 0.601] | 0.866 [0.823, 0.905] | 0.926 [0.897, 0.954] | 2.55 [2.18, 2.97] | 0.512 [0.456, 0.572] | 20.6 [15.3, 26.3] | 0.096 [0.073, 0.118] |
| fixed:M2f_flow | 1.00 [1.00, 1.00] | 0.555 [0.498, 0.611] | 0.866 [0.823, 0.905] | 0.926 [0.894, 0.954] | 2.57 [2.19, 3.02] | 0.527 [0.470, 0.583] | 20.7 [15.5, 26.1] | 0.096 [0.073, 0.120] |
| fixed:M2u_flow_unpaired | 0.99 [0.98, 1.00] | 0.226 [0.180, 0.276] | 0.503 [0.447, 0.560] | 0.638 [0.583, 0.693] | 6.35 [5.66, 7.06] | 0.283 [0.230, 0.339] | 46.6 [39.8, 53.8] | 0.211 [0.182, 0.241] |
| fixed:M3_fsm_perm | 1.00 [1.00, 1.00] | 0.519 [0.459, 0.580] | 0.845 [0.802, 0.887] | 0.926 [0.895, 0.954] | 2.58 [2.21, 2.96] | 0.516 [0.459, 0.572] | 21.1 [16.0, 26.7] | 0.098 [0.076, 0.121] |
| fixed:M3b_site_perm | 1.00 [1.00, 1.00] | 0.074 [0.046, 0.106] | 0.284 [0.235, 0.336] | 0.346 [0.294, 0.404] | 9.12 [8.43, 9.81] | 0.081 [0.049, 0.113] | 85.1 [78.5, 92.3] | 0.381 [0.351, 0.411] |
| fixed:M5_fsm_reject | 0.68 [0.63, 0.73] | 0.241 [0.194, 0.289] | 0.512 [0.457, 0.566] | 0.599 [0.551, 0.648] | 6.31 [5.71, 6.89] | 0.219 [0.175, 0.265] | 58.7 [51.8, 65.7] | 0.264 [0.233, 0.295] |
| team:M2_fsm | 1.00 [1.00, 1.00] | 0.516 [0.456, 0.572] | 0.834 [0.792, 0.873] | 0.922 [0.890, 0.951] | 2.69 [2.29, 3.10] | 0.516 [0.459, 0.576] | 22.1 [16.8, 27.6] | 0.102 [0.079, 0.127] |
| team:M2c_fsm_ctx | 1.00 [1.00, 1.00] | 0.502 [0.445, 0.562] | 0.834 [0.788, 0.876] | 0.922 [0.890, 0.951] | 2.69 [2.29, 3.13] | 0.512 [0.452, 0.573] | 22.1 [16.8, 27.7] | 0.102 [0.078, 0.129] |
| team:M2f_flow | 1.00 [1.00, 1.00] | 0.541 [0.481, 0.597] | 0.855 [0.816, 0.898] | 0.926 [0.890, 0.954] | 2.70 [2.29, 3.16] | 0.555 [0.495, 0.611] | 22.3 [17.0, 28.0] | 0.103 [0.080, 0.128] |
| team:M2u_flow_unpaired | 0.99 [0.98, 1.00] | 0.223 [0.174, 0.269] | 0.510 [0.454, 0.570] | 0.645 [0.591, 0.704] | 6.36 [5.67, 7.10] | 0.265 [0.216, 0.315] | 47.2 [40.8, 54.2] | 0.213 [0.184, 0.243] |
| team:M3_fsm_perm | 0.99 [0.97, 1.00] | 0.506 [0.446, 0.562] | 0.811 [0.765, 0.856] | 0.916 [0.882, 0.946] | 2.84 [2.45, 3.26] | 0.516 [0.460, 0.576] | 22.4 [17.3, 28.2] | 0.103 [0.081, 0.127] |
| team:M3b_site_perm | 1.00 [1.00, 1.00] | 0.074 [0.046, 0.106] | 0.284 [0.233, 0.335] | 0.346 [0.294, 0.403] | 9.14 [8.46, 9.82] | 0.081 [0.049, 0.117] | 85.4 [78.3, 92.2] | 0.382 [0.351, 0.414] |
| team:M5_fsm_reject | 1.00 [0.99, 1.00] | 0.131 [0.095, 0.170] | 0.258 [0.209, 0.311] | 0.443 [0.382, 0.502] | 8.80 [8.13, 9.53] | 0.085 [0.053, 0.120] | 64.6 [58.4, 70.8] | 0.290 [0.265, 0.318] |

Paired differences (A - B):

| A - B | fn Top-1 | fn Top-5 | EXAM |
|---|---|---|---|
| team:M2f_flow - M1s_text_seq | 0.049 [0.000, 0.099] | 0.110 [0.073, 0.149] | -0.062 [-0.092, -0.031] |
| fixed:M2f_flow - M1s_text_seq | 0.064 [0.018, 0.106] | 0.110 [0.073, 0.151] | -0.069 [-0.099, -0.039] |
| fixed:M2_fsm - fixed:M2f_flow | 0.000 [0.000, 0.000] | 0.000 [0.000, 0.000] | 0.000 [0.000, 0.000] |
| fixed:M2_fsm - fixed:M3_fsm_perm | 0.035 [0.014, 0.057] | -0.001 [-0.001, 0.000] | -0.002 [-0.007, 0.003] |
| fixed:M2_fsm - team:M2_fsm | 0.039 [0.004, 0.074] | 0.004 [0.000, 0.011] | -0.006 [-0.012, -0.000] |
| team:M2_fsm - team:M2f_flow | -0.025 [-0.046, -0.011] | -0.004 [-0.011, 0.000] | -0.001 [-0.005, 0.003] |
| fixed:M2c_fsm_ctx - fixed:M2_fsm | -0.014 [-0.028, -0.004] | 0.000 [0.000, 0.000] | -0.000 [-0.005, 0.003] |
| fixed:M2f_flow - fixed:M3b_site_perm | 0.481 [0.424, 0.537] | 0.580 [0.524, 0.637] | -0.285 [-0.317, -0.255] |
| fixed:M5_fsm_reject - M1u_text_unpaired | 0.078 [0.025, 0.136] | 0.201 [0.135, 0.270] | -0.197 [-0.243, -0.148] |
| fixed:M5_fsm_reject - fixed:M2u_flow_unpaired | 0.015 [-0.041, 0.073] | -0.040 [-0.096, 0.015] | 0.054 [0.030, 0.077] |
| fixed:M2u_flow_unpaired - M1u_text_unpaired | 0.064 [0.014, 0.117] | 0.241 [0.176, 0.303] | -0.250 [-0.291, -0.209] |
| fixed:M5_fsm_reject - team:M5_fsm_reject | 0.110 [0.053, 0.168] | 0.156 [0.084, 0.225] | -0.026 [-0.055, 0.003] |
| M1s_text_seq - M1_text_bag | 0.090 [0.003, 0.176] | 0.115 [0.052, 0.181] | -0.136 [-0.174, -0.098] |
| M4_sbfl - fixed:M2_fsm | 0.052 [-0.017, 0.121] | 0.026 [-0.006, 0.057] | -0.055 [-0.080, -0.033] |

Per operator: fn Top-1 / EXAM

| operator | n | M1s_text_seq | M1u_text_unpaired | team:M2f_flow | fixed:M2f_flow | fixed:M2_fsm | fixed:M3_fsm_perm | fixed:M5_fsm_reject | M4_sbfl |
|---|---|---|---|---|---|---|---|---|---|
| ARITH | 8 | 0.88 / 0.04 | 0.25 / 0.29 | 0.62 / 0.31 | 0.88 / 0.20 | 0.88 / 0.20 | 0.75 / 0.21 | 0.29 / 0.56 | 0.75 / 0.06 |
| BOOL_OP | 4 | 0.75 / 0.02 | 0.25 / 0.50 | 0.75 / 0.01 | 0.75 / 0.01 | 0.75 / 0.01 | 0.75 / 0.01 | 0.05 / 0.50 | 0.33 / 0.06 |
| CMP_OP | 17 | 0.82 / 0.02 | 0.18 / 0.56 | 0.94 / 0.01 | 0.94 / 0.01 | 0.94 / 0.01 | 0.94 / 0.01 | 0.09 / 0.51 | 0.69 / 0.05 |
| CONST_OFF1 | 4 | 1.00 / 0.04 | 0.00 / 0.22 | 0.50 / 0.19 | 1.00 / 0.03 | 1.00 / 0.03 | 1.00 / 0.03 | 0.05 / 0.50 | 1.00 / 0.01 |
| EARLY_RETURN | 62 | 0.10 / 0.29 | 0.13 / 0.48 | 0.44 / 0.11 | 0.45 / 0.11 | 0.45 / 0.11 | 0.44 / 0.10 | 0.17 / 0.18 | 0.59 / 0.03 |
| NEG_COND | 24 | 0.83 / 0.02 | 0.21 / 0.49 | 0.88 / 0.01 | 0.88 / 0.01 | 0.88 / 0.01 | 0.83 / 0.01 | 0.08 / 0.51 | 0.66 / 0.01 |
| REMOVE_CALL | 10 | 0.70 / 0.05 | 0.20 / 0.36 | 0.30 / 0.03 | 0.30 / 0.03 | 0.30 / 0.03 | 0.30 / 0.03 | 0.04 / 0.41 | 0.48 / 0.05 |
| REMOVE_RAISE | 12 | 0.58 / 0.04 | 0.42 / 0.28 | 0.50 / 0.04 | 0.50 / 0.04 | 0.50 / 0.04 | 0.50 / 0.04 | 0.51 / 0.15 | 0.96 / 0.01 |
| RETRY_LIMIT | 14 | 0.71 / 0.21 | 0.21 / 0.57 | 0.71 / 0.42 | 0.71 / 0.42 | 0.71 / 0.42 | 0.50 / 0.40 | 0.18 / 0.53 | 0.57 / 0.24 |
| VAR_REPLACE | 128 | 0.48 / 0.19 | 0.13 / 0.46 | 0.47 / 0.10 | 0.46 / 0.09 | 0.46 / 0.09 | 0.43 / 0.10 | 0.33 / 0.16 | 0.56 / 0.03 |

### Cohort `log` (97 log-visible mutants), mean [95% bootstrap CI]

| method | detected | fn Top-1 | fn Top-3 | fn Top-5 | fn mean rank | line Top-5 | wasted lines | EXAM |
|---|---|---|---|---|---|---|---|---|
| M0_random | 1.00 [1.00, 1.00] | 0.082 [0.031, 0.144] | 0.216 [0.144, 0.299] | 0.381 [0.278, 0.474] | 7.20 [6.40, 8.09] | 0.021 [0.000, 0.052] | 116.5 [102.8, 129.3] | 0.520 [0.463, 0.580] |
| M1_text_bag | 1.00 [1.00, 1.00] | 0.897 [0.825, 0.959] | 0.979 [0.948, 1.000] | 0.979 [0.948, 1.000] | 1.21 [1.06, 1.38] | 0.852 [0.783, 0.918] | 6.2 [3.0, 10.1] | 0.032 [0.017, 0.049] |
| M1s_text_seq | 1.00 [1.00, 1.00] | 0.454 [0.351, 0.557] | 0.918 [0.857, 0.969] | 0.991 [0.974, 1.000] | 2.01 [1.75, 2.33] | 0.165 [0.093, 0.247] | 37.4 [30.4, 44.5] | 0.170 [0.140, 0.203] |
| M1u_text_unpaired | 1.00 [1.00, 1.00] | 0.062 [0.021, 0.113] | 0.196 [0.124, 0.278] | 0.381 [0.289, 0.485] | 6.95 [6.13, 7.79] | 0.010 [0.000, 0.031] | 97.9 [86.3, 109.5] | 0.438 [0.386, 0.490] |
| M4_sbfl | 1.00 [1.00, 1.00] | 0.781 [0.726, 0.834] | 0.997 [0.992, 1.000] | 1.000 [1.000, 1.000] | 1.27 [1.19, 1.35] | 0.942 [0.914, 0.966] | 1.2 [1.0, 1.5] | 0.010 [0.009, 0.011] |
| fixed:M2_fsm | 1.00 [1.00, 1.00] | 0.794 [0.711, 0.866] | 0.990 [0.969, 1.000] | 0.990 [0.969, 1.000] | 1.35 [1.19, 1.54] | 0.082 [0.031, 0.144] | 77.4 [69.5, 85.7] | 0.347 [0.313, 0.384] |
| fixed:M2c_fsm_ctx | 1.00 [1.00, 1.00] | 0.794 [0.711, 0.876] | 0.990 [0.969, 1.000] | 0.990 [0.969, 1.000] | 1.35 [1.20, 1.56] | 0.082 [0.031, 0.134] | 81.6 [73.7, 90.1] | 0.365 [0.330, 0.400] |
| fixed:M2f_flow | 1.00 [1.00, 1.00] | 0.794 [0.711, 0.866] | 0.990 [0.969, 1.000] | 0.990 [0.969, 1.000] | 1.35 [1.19, 1.56] | 0.082 [0.031, 0.144] | 77.4 [68.9, 85.4] | 0.347 [0.311, 0.383] |
| fixed:M2u_flow_unpaired | 1.00 [1.00, 1.00] | 0.072 [0.031, 0.124] | 0.454 [0.351, 0.557] | 0.536 [0.443, 0.639] | 6.56 [5.56, 7.61] | 0.000 [0.000, 0.000] | 148.4 [141.4, 155.0] | 0.661 [0.631, 0.689] |
| fixed:M3_fsm_perm | 1.00 [1.00, 1.00] | 0.794 [0.701, 0.866] | 0.990 [0.969, 1.000] | 0.990 [0.969, 1.000] | 1.35 [1.20, 1.55] | 0.082 [0.031, 0.144] | 72.5 [64.3, 81.4] | 0.325 [0.287, 0.366] |
| fixed:M3b_site_perm | 1.00 [1.00, 1.00] | 0.170 [0.098, 0.242] | 0.327 [0.229, 0.419] | 0.362 [0.270, 0.455] | 8.93 [7.76, 10.05] | 0.041 [0.010, 0.082] | 131.9 [122.6, 139.9] | 0.588 [0.547, 0.625] |
| fixed:M5_fsm_reject | 0.79 [0.71, 0.88] | 0.257 [0.175, 0.341] | 0.576 [0.486, 0.666] | 0.668 [0.582, 0.751] | 5.14 [4.30, 6.03] | 0.005 [0.003, 0.006] | 112.6 [103.5, 121.5] | 0.503 [0.462, 0.542] |
| team:M2_fsm | 1.00 [1.00, 1.00] | 0.773 [0.691, 0.856] | 0.969 [0.928, 1.000] | 0.990 [0.969, 1.000] | 1.40 [1.23, 1.62] | 0.062 [0.021, 0.113] | 83.9 [75.7, 92.4] | 0.376 [0.341, 0.412] |
| team:M2c_fsm_ctx | 1.00 [1.00, 1.00] | 0.804 [0.722, 0.876] | 0.969 [0.928, 1.000] | 0.990 [0.969, 1.000] | 1.34 [1.18, 1.54] | 0.062 [0.021, 0.113] | 83.9 [75.9, 92.3] | 0.376 [0.339, 0.412] |
| team:M2f_flow | 1.00 [1.00, 1.00] | 0.773 [0.691, 0.845] | 0.969 [0.928, 1.000] | 0.990 [0.969, 1.000] | 1.40 [1.23, 1.60] | 0.062 [0.021, 0.113] | 75.3 [67.1, 83.4] | 0.338 [0.302, 0.374] |
| team:M2u_flow_unpaired | 1.00 [1.00, 1.00] | 0.082 [0.031, 0.144] | 0.474 [0.371, 0.577] | 0.567 [0.464, 0.660] | 6.42 [5.43, 7.48] | 0.000 [0.000, 0.000] | 148.3 [141.8, 154.6] | 0.661 [0.631, 0.688] |
| team:M3_fsm_perm | 1.00 [1.00, 1.00] | 0.804 [0.722, 0.876] | 0.969 [0.928, 1.000] | 0.969 [0.938, 1.000] | 1.38 [1.19, 1.62] | 0.062 [0.021, 0.113] | 68.3 [59.4, 76.9] | 0.306 [0.269, 0.347] |
| team:M3b_site_perm | 1.00 [1.00, 1.00] | 0.180 [0.108, 0.253] | 0.327 [0.236, 0.419] | 0.362 [0.274, 0.455] | 8.97 [7.81, 10.18] | 0.041 [0.010, 0.082] | 136.3 [127.4, 144.6] | 0.608 [0.568, 0.646] |
| team:M5_fsm_reject | 1.00 [1.00, 1.00] | 0.093 [0.041, 0.155] | 0.186 [0.113, 0.268] | 0.474 [0.371, 0.577] | 8.37 [7.34, 9.39] | 0.000 [0.000, 0.000] | 143.3 [136.4, 150.6] | 0.638 [0.605, 0.670] |

Paired differences (A - B):

| A - B | fn Top-1 | fn Top-5 | EXAM |
|---|---|---|---|
| team:M2f_flow - M1s_text_seq | 0.320 [0.216, 0.433] | -0.002 [-0.031, 0.026] | 0.168 [0.117, 0.221] |
| fixed:M2f_flow - M1s_text_seq | 0.340 [0.227, 0.454] | -0.002 [-0.031, 0.026] | 0.177 [0.126, 0.228] |
| fixed:M2_fsm - fixed:M2f_flow | 0.000 [0.000, 0.000] | 0.000 [0.000, 0.000] | 0.000 [0.000, 0.000] |
| fixed:M2_fsm - fixed:M3_fsm_perm | 0.000 [0.000, 0.000] | 0.000 [0.000, 0.000] | 0.022 [-0.003, 0.048] |
| fixed:M2_fsm - team:M2_fsm | 0.021 [0.000, 0.052] | 0.000 [0.000, 0.000] | -0.029 [-0.044, -0.012] |
| team:M2_fsm - team:M2f_flow | 0.000 [0.000, 0.000] | 0.000 [0.000, 0.000] | 0.038 [0.021, 0.054] |
| fixed:M2c_fsm_ctx - fixed:M2_fsm | 0.000 [0.000, 0.000] | 0.000 [0.000, 0.000] | 0.019 [0.007, 0.030] |
| fixed:M2f_flow - fixed:M3b_site_perm | 0.624 [0.515, 0.732] | 0.628 [0.534, 0.723] | -0.241 [-0.286, -0.192] |
| fixed:M5_fsm_reject - M1u_text_unpaired | 0.195 [0.115, 0.278] | 0.286 [0.173, 0.403] | 0.065 [0.004, 0.132] |
| fixed:M5_fsm_reject - fixed:M2u_flow_unpaired | 0.185 [0.101, 0.277] | 0.132 [0.031, 0.235] | -0.158 [-0.191, -0.123] |
| fixed:M2u_flow_unpaired - M1u_text_unpaired | 0.010 [-0.041, 0.072] | 0.155 [0.031, 0.278] | 0.223 [0.174, 0.271] |
| fixed:M5_fsm_reject - team:M5_fsm_reject | 0.164 [0.049, 0.275] | 0.193 [0.076, 0.314] | -0.136 [-0.174, -0.095] |
| M1s_text_seq - M1_text_bag | -0.443 [-0.546, -0.340] | 0.012 [-0.017, 0.052] | 0.138 [0.103, 0.175] |
| M4_sbfl - fixed:M2_fsm | -0.013 [-0.114, 0.088] | 0.010 [0.000, 0.031] | -0.337 [-0.375, -0.298] |

Per operator: fn Top-1 / EXAM

| operator | n | M1s_text_seq | M1u_text_unpaired | team:M2f_flow | fixed:M2f_flow | fixed:M2_fsm | fixed:M3_fsm_perm | fixed:M5_fsm_reject | M4_sbfl |
|---|---|---|---|---|---|---|---|---|---|
| EARLY_RETURN | 44 | 0.43 / 0.20 | 0.02 / 0.48 | 0.82 / 0.30 | 0.84 / 0.31 | 0.84 / 0.31 | 0.84 / 0.29 | 0.26 / 0.50 | 0.80 / 0.01 |
| LOG_REMOVE | 42 | 0.48 / 0.16 | 0.07 / 0.41 | 0.79 / 0.28 | 0.81 / 0.29 | 0.81 / 0.29 | 0.81 / 0.26 | 0.27 / 0.46 | 0.76 / 0.01 |
| SWALLOW_EXC | 11 | 0.45 / 0.11 | 0.18 / 0.36 | 0.55 / 0.70 | 0.55 / 0.70 | 0.55 / 0.70 | 0.55 / 0.72 | 0.19 / 0.66 | 0.76 / 0.01 |

### Detection without a paired healthy run of the same request

Detected = at least one faulty request is flagged. FSM: the request is not fully accepted while its healthy run is accepted (column 'flagged'), or simply not accepted (column 'rejected', no healthy run used). Text: a template or bigram never seen in the healthy runs of other requests. False alarms: healthy requests flagged (leave the request out for text).

| detector | visible mutants detected | false alarms on healthy requests |
|---|---|---|
| M1u text unpaired | 379/380 | 14/70 |
| FSM team, flagged | 55/380 | 62/70 |
| FSM team, rejected | 379/380 | 62/70 |
| FSM fixed, flagged | 270/380 | 0/70 |
| FSM fixed, rejected | 270/380 | 0/70 |

Healthy-run statement coverage: 201/226. Run time: 21.5 s (setup and all program runs: 9.3 s); localization seconds per method: {'M0_random': 0.04, 'M1_text_bag': 0.65, 'M1s_text_seq': 0.28, 'M1u_text_unpaired': 0.64, 'M4_sbfl': 0.31, 'team:M2f_flow': 0.45, 'team:M2_fsm': 0.52, 'team:M3_fsm_perm': 0.38, 'team:M3b_site_perm': 0.32, 'team:M2u_flow_unpaired': 1.26, 'team:M5_fsm_reject': 1.07, 'team:M2c_fsm_ctx': 0.52, 'fixed:M2f_flow': 0.45, 'fixed:M2_fsm': 0.48, 'fixed:M3_fsm_perm': 0.41, 'fixed:M3b_site_perm': 0.33, 'fixed:M2u_flow_unpaired': 1.26, 'fixed:M5_fsm_reject': 0.24, 'fixed:M2c_fsm_ctx': 0.51}.

### FSM (team mode) vs healthy run: causes

Healthy requests fully accepted: 8/70 with the team template matcher, 22/70 with the true log site of each record (oracle). Requests rejected with oracle sites have an FSM structure cause; requests accepted only with oracle sites have a template cause.

| cause | rejected requests | records | minimal example |
|---|---|---|---|
| raise_falls_through_cross_method | 31 | 0 | r004: after line 61 'cart is empty' the FSM allows lines ['67', '70', '72'], observed line 234 'order rejected: invalid cart'<br>r005: after line 67 'unknown item in cart' the FSM allows lines ['67', '70', '72'], observed line 234 'order rejected: invalid cart' |
| handler_only_from_try_end | 17 | 0 | r010: after line 148 'charging primary provider' the FSM allows lines ['151'], observed line 154 'primary provider error attempt 1'<br>r011: after line 148 'charging primary provider' the FSM allows lines ['151'], observed line 154 'primary provider error attempt 1' |
| template:format_arg_template | 14 | 0 | r000: first wrong record line 87 'cart total 6'<br>r001: first wrong record line 87 'cart total 68' |
| unmatched:format_arg_template | 0 | 57 | line 87: message 'cart total 6', CPG template 'coupon applied <*> coupon below minimum coupon not recognized <*>'<br>line 87: message 'cart total 68', CPG template 'coupon applied <*> coupon below minimum coupon not recognized <*>' |
| ambiguous:duplicate_template(format_arg_template at line 154) | 0 | 18 | line 151: message 'primary charge succeeded' also matches line(s) ['154'] with template ['primary charge succeeded <*>'] |

### FSM (fixed mode) vs healthy run: causes

Healthy requests fully accepted: 70/70 with the team template matcher, 70/70 with the true log site of each record (oracle). Requests rejected with oracle sites have an FSM structure cause; requests accepted only with oracle sites have a template cause.

| cause | rejected requests | records | minimal example |
|---|---|---|---|
