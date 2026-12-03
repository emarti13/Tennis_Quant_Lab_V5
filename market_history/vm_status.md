# Server status, 2026-12-03T08:50:11+00:00

Code: `2290302 feat: live paper alerts can post to a Discord channel through its webhook`  
Disk free: 31.0 GB  
Services: tql-paper active, tql-live active, tql-daily.timer active  
Live logger command: `/home/ubuntu/tql/.venv/bin/python scripts/log_kalshi_live.py --minutes 1440 --interval 10`  
Live polling gap (median seconds between a match's rows, latest day): 10

Tests (pass): `530 passed, 7 skipped in 83.96s (0:01:23)`

## Problems

- none

## Live score log (last 7 days)

| day | rows | matches |
|---|---|---|
| 2026-11-27 | 23403 | 34 |
| 2026-11-28 | 11697 | 17 |
| 2026-11-29 | 41230 | 75 |
| 2026-11-30 | 46149 | 73 |
| 2026-12-01 | 56926 | 89 |
| 2026-12-02 | 25855 | 41 |
| 2026-12-03 | 3519 | 4 |

## Registered forward tests (paper)

| test | status | settled / needed | cents per contract | 95% range | note |
|---|---|---|---|---|---|
| inplay_breaker_2026-11-18 | running | 0 / 300 |  |  | 0 scored; other tours 119 |
| inplay_fade_2026-11-18 | running | 282 / 300 | -3.715 | [-8.177, 0.968] | 282 scored |
| inplay_maker_2026-11-19 | FAIL | 310 / 300 | -1.51 | [-2.992, -0.024] | 310 scored matches; -1.51c per contract |
| inplay_serve_out_2026-11-18 | running | 0 / 300 |  |  | 0 scored; other tours 230 |
| kalshi_blend_2026-11-04 | running | 11 / 300 | -1.359 | [-2.98, 0.083] | P&L -5.045c on 11 settled; 5 of 11 clear on signals alone |
| longshot_2026-11-03 | FAIL | 377 / 300 | -0.616 | [-3.844, 2.432] | favourite won 0.878 |
| season_end_2026-11-03 | running | 68 / 300 | 2.695 | [-8.178, 13.296] | favourite won 0.5 |
| wall_2026-11-21 | running | 75 / 300 | -1.046 | [-1.683, -0.342] | beat the close 0.48; P&L 2.534c |

## Paper market-making (settled markets)

| setting | markets | contracts | held $ | held after fee $ | marked $ |
|---|---|---|---|---|---|
| 0.03 | 3092 | 13591 | -397.67 | -397.67 | -342.38 |
| 0.05 | 3092 | 4211 | -328.06 | -328.06 | -244.73 |
| join | 3092 | 385263 | -4887.39 | -4887.39 | -1226.52 |

run_failures.log: 1 lines

Settle output:
```
h=0.03: markets 3092, contracts 13591, marked $-342.38, held $-397.67
h=0.05: markets 3092, contracts 4211, marked $-244.73, held $-328.06
h=join: markets 3092, contracts 385263, marked $-1226.52, held $-4887.39
```
