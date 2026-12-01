# Server status, 2026-12-01T08:52:41+00:00

Code: `2290302 feat: live paper alerts can post to a Discord channel through its webhook`  
Disk free: 31.0 GB  
Services: tql-paper active, tql-live active, tql-daily.timer active  
Live logger command: `/home/ubuntu/tql/.venv/bin/python scripts/log_kalshi_live.py --minutes 1440 --interval 10`  
Live polling gap (median seconds between a match's rows, latest day): 10

Tests (pass): `530 passed, 7 skipped in 99.34s (0:01:39)`

## Problems

- none

## Live score log (last 7 days)

| day | rows | matches |
|---|---|---|
| 2026-11-25 | 50848 | 48 |
| 2026-11-26 | 24452 | 38 |
| 2026-11-27 | 23403 | 34 |
| 2026-11-28 | 11697 | 17 |
| 2026-11-29 | 41230 | 75 |
| 2026-11-30 | 46149 | 73 |
| 2026-12-01 | 9924 | 6 |

## Registered forward tests (paper)

| test | status | settled / needed | cents per contract | 95% range | note |
|---|---|---|---|---|---|
| inplay_breaker_2026-11-18 | running | 0 / 300 |  |  | 0 scored; other tours 94 |
| inplay_fade_2026-11-18 | running | 240 / 300 | -3.564 | [-8.246, 1.514] | 240 scored |
| inplay_maker_2026-11-19 | running | 242 / 300 | -2.022 | [-3.657, -0.52] | 242 scored matches; -2.022c per contract |
| inplay_serve_out_2026-11-18 | running | 0 / 300 |  |  | 0 scored; other tours 186 |
| kalshi_blend_2026-11-04 | running | 11 / 300 | -1.359 | [-2.98, 0.083] | P&L -5.045c on 11 settled; 5 of 11 clear on signals alone |
| longshot_2026-11-03 | FAIL | 347 / 300 | -0.302 | [-3.791, 2.826] | favourite won 0.8818 |
| season_end_2026-11-03 | running | 68 / 300 | 2.695 | [-8.178, 13.296] | favourite won 0.5 |
| wall_2026-11-21 | running | 60 / 300 | -1.103 | [-1.831, -0.258] | beat the close 0.467; P&L 3.304c |

## Paper market-making (settled markets)

| setting | markets | contracts | held $ | held after fee $ | marked $ |
|---|---|---|---|---|---|
| 0.03 | 2902 | 12660 | -424.66 | -424.66 | -349.64 |
| 0.05 | 2902 | 3932 | -300.19 | -300.19 | -251.77 |
| join | 2902 | 363714 | -4121.92 | -4121.92 | -1112.93 |

run_failures.log: 1 lines

Settle output:
```
h=0.03: markets 2902, contracts 12660, marked $-349.64, held $-424.66
h=0.05: markets 2902, contracts 3932, marked $-251.77, held $-300.19
h=join: markets 2902, contracts 363714, marked $-1112.93, held $-4121.92
```
