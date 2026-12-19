| build | Vivado | directive | extra phys_opt | WNS | WHS | LUT | FF | pred LUT | pred FF | power (W, vectorless?) |
|---|---|---|---|---|---|---|---|---|---|---|
| fixed_A@pol0 | 2025.2 | Explore | disabled (matched flow, all builds) | 0.179 | 0.081 | 2228 | 4090 | 1025 | 1604 | 0.140 (Medium) |
| fixed_A@pol0/ExtraNetDelay_high | 2025.2 | ExtraNetDelay_high | disabled (matched flow, all builds) | 0.052 | 0.065 | 2225 | 4090 | 1022 | 1604 | 0.140 (Medium) |
| fixed_A@pol0/ExtraTimingOpt | 2025.2 | ExtraTimingOpt | disabled (matched flow, all builds) | 0.228 | 0.052 | 2226 | 4090 | 1023 | 1604 | 0.142 (Medium) |
| fixed_A@pol0/WLDrivenBlockPlacement | 2025.2 | WLDrivenBlockPlacement | disabled (matched flow, all builds) | -0.047 | 0.065 | 2228 | 4090 | 1025 | 1604 | 0.139 (Medium) |
| fixed_B@pol0 | 2025.2 | Explore | disabled (matched flow, all builds) | 0.035 | 0.027 | 2389 | 4804 | 1170 | 2312 | 0.141 (Medium) |
| fixed_B@pol0/ExtraNetDelay_high | 2025.2 | ExtraNetDelay_high | disabled (matched flow, all builds) | 0.317 | 0.050 | 2395 | 4804 | 1176 | 2312 | 0.139 (Medium) |
| fixed_B@pol0/ExtraTimingOpt | 2025.2 | ExtraTimingOpt | disabled (matched flow, all builds) | 0.137 | 0.041 | 2401 | 4804 | 1182 | 2312 | 0.145 (Medium) |
| fixed_B@pol0/WLDrivenBlockPlacement | 2025.2 | WLDrivenBlockPlacement | disabled (matched flow, all builds) | 0.250 | 0.082 | 2390 | 4804 | 1171 | 2312 | 0.141 (Medium) |
| runtime@pol0 | 2025.2 | Explore | disabled (matched flow, all builds) | -0.288 | 0.026 | 2875 | 5160 | 1672 | 2632 | 0.152 (Medium) |
| runtime@pol0/ExtraNetDelay_high | 2025.2 | ExtraNetDelay_high | disabled (matched flow, all builds) | 0.081 | 0.122 | 2876 | 5160 | 1673 | 2632 | 0.152 (Medium) |
| runtime@pol0/ExtraTimingOpt | 2025.2 | ExtraTimingOpt | disabled (matched flow, all builds) | -0.040 | 0.057 | 2881 | 5160 | 1676 | 2632 | 0.156 (Medium) |
| runtime@pol0/WLDrivenBlockPlacement | 2025.2 | WLDrivenBlockPlacement | disabled (matched flow, all builds) | 0.055 | 0.026 | 2876 | 5160 | 1673 | 2632 | 0.152 (Medium) |
| runtime@pol3 | 2025.2 | Explore | disabled (matched flow, all builds) | -0.141 | 0.053 | 2876 | 5160 | 1673 | 2632 | 0.154 (Medium) |


**runtime@pol0 vs fixed_B@pol0:** LUT +486 (+20.34%), FF +356 (+7.41%)  [whole design]

**runtime@pol0 vs fixed_A@pol0:** LUT +647 (+29.04%), FF +1070 (+26.16%)  [whole design]

**fixed_B vs fixed_A:** LUT +161 (+7.23%), FF +714 (+17.46%)  [whole design]

### Placement-directive sweep (same RTL, same flow; only the placement directive differs)
| build | directive | WNS | WHS | LUT | FF |
|---|---|---|---|---|---|
| fixed_A@pol0 | Explore | 0.179 | 0.081 | 2228 | 4090 |
| fixed_A@pol0 | ExtraNetDelay_high | 0.052 | 0.065 | 2225 | 4090 |
| fixed_A@pol0 | ExtraTimingOpt | 0.228 | 0.052 | 2226 | 4090 |
| fixed_A@pol0 | WLDrivenBlockPlacement | -0.047 | 0.065 | 2228 | 4090 |
| fixed_B@pol0 | Explore | 0.035 | 0.027 | 2389 | 4804 |
| fixed_B@pol0 | ExtraNetDelay_high | 0.317 | 0.050 | 2395 | 4804 |
| fixed_B@pol0 | ExtraTimingOpt | 0.137 | 0.041 | 2401 | 4804 |
| fixed_B@pol0 | WLDrivenBlockPlacement | 0.250 | 0.082 | 2390 | 4804 |
| runtime@pol0 | Explore | -0.288 | 0.026 | 2875 | 5160 |
| runtime@pol0 | ExtraNetDelay_high | 0.081 | 0.122 | 2876 | 5160 |
| runtime@pol0 | ExtraTimingOpt | -0.040 | 0.057 | 2881 | 5160 |
| runtime@pol0 | WLDrivenBlockPlacement | 0.055 | 0.026 | 2876 | 5160 |
| runtime@pol3 | Explore | -0.141 | 0.053 | 2876 | 5160 |

### Checks
- several directives present: when reporting, state ALL directives tried and how the reported one was chosen
- power for fixed_A@pol0 is vectorless (no activity file): do not use it to compare designs
- power for fixed_A@pol0/ExtraNetDelay_high is vectorless (no activity file): do not use it to compare designs
- power for fixed_A@pol0/ExtraTimingOpt is vectorless (no activity file): do not use it to compare designs
- TIMING FAIL: fixed_A@pol0/WLDrivenBlockPlacement WNS=-0.047 WHS=0.065
- power for fixed_A@pol0/WLDrivenBlockPlacement is vectorless (no activity file): do not use it to compare designs
- thin margin: fixed_B@pol0 WNS=0.035 WHS=0.027 (< 50 ps)
- power for fixed_B@pol0 is vectorless (no activity file): do not use it to compare designs
- power for fixed_B@pol0/ExtraNetDelay_high is vectorless (no activity file): do not use it to compare designs
- thin margin: fixed_B@pol0/ExtraTimingOpt WNS=0.137 WHS=0.041 (< 50 ps)
- power for fixed_B@pol0/ExtraTimingOpt is vectorless (no activity file): do not use it to compare designs
- power for fixed_B@pol0/WLDrivenBlockPlacement is vectorless (no activity file): do not use it to compare designs
- TIMING FAIL: runtime@pol0 WNS=-0.288 WHS=0.026
- power for runtime@pol0 is vectorless (no activity file): do not use it to compare designs
- power for runtime@pol0/ExtraNetDelay_high is vectorless (no activity file): do not use it to compare designs
- TIMING FAIL: runtime@pol0/ExtraTimingOpt WNS=-0.040 WHS=0.057
- power for runtime@pol0/ExtraTimingOpt is vectorless (no activity file): do not use it to compare designs
- thin margin: runtime@pol0/WLDrivenBlockPlacement WNS=0.055 WHS=0.026 (< 50 ps)
- power for runtime@pol0/WLDrivenBlockPlacement is vectorless (no activity file): do not use it to compare designs
- TIMING FAIL: runtime@pol3 WNS=-0.141 WHS=0.053
- power for runtime@pol3 is vectorless (no activity file): do not use it to compare designs
