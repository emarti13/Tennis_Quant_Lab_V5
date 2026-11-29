# Server status, 2026-11-29T08:37:55+00:00

Code: `2290302 feat: live paper alerts can post to a Discord channel through its webhook`  
Disk free: 31.0 GB  
Services: tql-paper active, tql-live active, tql-daily.timer active  
Live logger command: `/home/ubuntu/tql/.venv/bin/python scripts/log_kalshi_live.py --minutes 1440 --interval 10`  
Live polling gap (median seconds between a match's rows, latest day): 10

Tests (pass): `530 passed, 7 skipped in 84.60s (0:01:24)`

## Problems

- none

## Live score log (last 7 days)

| day | rows | matches |
|---|---|---|
| 2026-11-23 | 51065 | 87 |
| 2026-11-24 | 73208 | 91 |
| 2026-11-25 | 50848 | 48 |
| 2026-11-26 | 24452 | 38 |
| 2026-11-27 | 23403 | 34 |
| 2026-11-28 | 11697 | 17 |
| 2026-11-29 | 3076 | 9 |

## Registered forward tests (paper)

| test | status | settled / needed | cents per contract | 95% range | note |
|---|---|---|---|---|---|
| inplay_breaker_2026-11-18 | running | 0 / 300 |  |  | 0 scored; other tours 71 |
| inplay_fade_2026-11-18 | running | 196 / 300 | -4.618 | [-9.993, 0.8] | 196 scored |
| inplay_maker_2026-11-19 | running | 172 / 300 | -1.962 | [-3.854, -0.092] | 172 scored matches; -1.962c per contract |
| inplay_serve_out_2026-11-18 | running | 0 / 300 |  |  | 0 scored; other tours 150 |
| kalshi_blend_2026-11-04 | running | 11 / 300 | -1.359 | [-2.98, 0.083] | P&L -5.045c on 11 settled; 5 of 11 clear on signals alone |
| longshot_2026-11-03 | running | 291 / 300 | -1.473 | [-5.182, 2.4] | favourite won 0.866 |
| season_end_2026-11-03 | running | 68 / 300 | 2.695 | [-8.178, 13.296] | favourite won 0.5 |
| wall_2026-11-21 | running | 48 / 300 | -1.19 | [-2.043, -0.229] | beat the close 0.417; P&L -0.034c |

## Paper market-making (settled markets)

| setting | markets | contracts | held $ | held after fee $ | marked $ |
|---|---|---|---|---|---|
| 0.03 | 2662 | 9732 | 75.45 | 75.45 | -237.71 |
| 0.05 | 2662 | 3028 | -98.25 | -98.25 | -194.59 |
| join | 2662 | 331394 | -4232.87 | -4232.87 | -1017.88 |

run_failures.log: 1 lines

Settle output:
```
h=0.03: markets 2662, contracts 9732, marked $-237.71, held $75.45
h=0.05: markets 2662, contracts 3028, marked $-194.59, held $-98.25
h=join: markets 2662, contracts 331394, marked $-1017.88, held $-4232.87
```
