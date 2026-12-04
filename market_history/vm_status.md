# Server status, 2026-12-04T09:08:30+00:00

Code: `2290302 feat: live paper alerts can post to a Discord channel through its webhook`  
Disk free: 31.0 GB  
Services: tql-paper active, tql-live active, tql-daily.timer active  
Live logger command: `/home/ubuntu/tql/.venv/bin/python scripts/log_kalshi_live.py --minutes 1440 --interval 10`  
Live polling gap (median seconds between a match's rows, latest day): 10

Tests (pass): `530 passed, 7 skipped in 94.68s (0:01:34)`

## Problems

- none

## Live score log (last 7 days)

| day | rows | matches |
|---|---|---|
| 2026-11-28 | 11697 | 17 |
| 2026-11-29 | 41230 | 75 |
| 2026-11-30 | 46149 | 73 |
| 2026-12-01 | 56926 | 89 |
| 2026-12-02 | 25855 | 41 |
| 2026-12-03 | 26244 | 32 |
| 2026-12-04 | 405 | 9 |

## Registered forward tests (paper)

| test | status | settled / needed | cents per contract | 95% range | note |
|---|---|---|---|---|---|
| inplay_breaker_2026-11-18 | running | 0 / 300 |  |  | 0 scored; other tours 123 |
| inplay_fade_2026-11-18 | running | 288 / 300 | -3.466 | [-8.123, 1.186] | 288 scored |
| inplay_maker_2026-11-19 | FAIL | 326 / 300 | -1.549 | [-3.132, -0.114] | 326 scored matches; -1.549c per contract |
| inplay_serve_out_2026-11-18 | running | 0 / 300 |  |  | 0 scored; other tours 242 |
| kalshi_blend_2026-11-04 | running | 11 / 300 | -1.359 | [-2.98, 0.083] | P&L -5.045c on 11 settled; 5 of 11 clear on signals alone |
| longshot_2026-11-03 | FAIL | 380 / 300 | -0.517 | [-3.873, 2.468] | favourite won 0.8789 |
| season_end_2026-11-03 | running | 68 / 300 | 2.695 | [-8.178, 13.296] | favourite won 0.5 |
| wall_2026-11-21 | running | 84 / 300 | -0.966 | [-1.569, -0.285] | beat the close 0.5; P&L 2.034c |

## Paper market-making (settled markets)

| setting | markets | contracts | held $ | held after fee $ | marked $ |
|---|---|---|---|---|---|
| 0.03 | 3130 | 13946 | -469.84 | -469.84 | -328.83 |
| 0.05 | 3130 | 4312 | -354.28 | -354.28 | -240.31 |
| join | 3130 | 389330 | -4827.19 | -4827.19 | -1229.63 |

run_failures.log: 1 lines

Settle output:
```
h=0.03: markets 3130, contracts 13946, marked $-328.83, held $-469.84
h=0.05: markets 3130, contracts 4312, marked $-240.31, held $-354.28
h=join: markets 3130, contracts 389330, marked $-1229.63, held $-4827.19
```
