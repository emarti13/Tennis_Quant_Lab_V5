# Server status, 2026-12-02T09:02:50+00:00

Code: `2290302 feat: live paper alerts can post to a Discord channel through its webhook`  
Disk free: 31.0 GB  
Services: tql-paper active, tql-live active, tql-daily.timer active  
Live logger command: `/home/ubuntu/tql/.venv/bin/python scripts/log_kalshi_live.py --minutes 1440 --interval 10`  
Live polling gap (median seconds between a match's rows, latest day): 10

Tests (pass): `530 passed, 7 skipped in 89.05s (0:01:29)`

## Problems

- none

## Live score log (last 7 days)

| day | rows | matches |
|---|---|---|
| 2026-11-26 | 24452 | 38 |
| 2026-11-27 | 23403 | 34 |
| 2026-11-28 | 11697 | 17 |
| 2026-11-29 | 41230 | 75 |
| 2026-11-30 | 46149 | 73 |
| 2026-12-01 | 56926 | 89 |
| 2026-12-02 | 1005 | 11 |

## Registered forward tests (paper)

| test | status | settled / needed | cents per contract | 95% range | note |
|---|---|---|---|---|---|
| inplay_breaker_2026-11-18 | running | 0 / 300 |  |  | 0 scored; other tours 112 |
| inplay_fade_2026-11-18 | running | 272 / 300 | -4.056 | [-8.707, 0.795] | 272 scored |
| inplay_maker_2026-11-19 | running | 294 / 300 | -1.552 | [-3.121, -0.078] | 294 scored matches; -1.552c per contract |
| inplay_serve_out_2026-11-18 | running | 0 / 300 |  |  | 0 scored; other tours 217 |
| kalshi_blend_2026-11-04 | running | 11 / 300 | -1.359 | [-2.98, 0.083] | P&L -5.045c on 11 settled; 5 of 11 clear on signals alone |
| longshot_2026-11-03 | FAIL | 373 / 300 | -0.726 | [-4.056, 2.533] | favourite won 0.8767 |
| season_end_2026-11-03 | running | 68 / 300 | 2.695 | [-8.178, 13.296] | favourite won 0.5 |
| wall_2026-11-21 | running | 71 / 300 | -1.237 | [-1.846, -0.497] | beat the close 0.465; P&L 1.664c |

## Paper market-making (settled markets)

| setting | markets | contracts | held $ | held after fee $ | marked $ |
|---|---|---|---|---|---|
| 0.03 | 3042 | 13123 | -354.66 | -354.66 | -344.00 |
| 0.05 | 3042 | 4008 | -315.98 | -315.98 | -250.57 |
| join | 3042 | 379950 | -4983.10 | -4983.10 | -1215.40 |

run_failures.log: 1 lines

Settle output:
```
h=0.03: markets 3042, contracts 13123, marked $-344.00, held $-354.66
h=0.05: markets 3042, contracts 4008, marked $-250.57, held $-315.98
h=join: markets 3042, contracts 379950, marked $-1215.40, held $-4983.10
```
