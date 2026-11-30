# Server status, 2026-11-30T08:41:29+00:00

Code: `2290302 feat: live paper alerts can post to a Discord channel through its webhook`  
Disk free: 30.9 GB  
Services: tql-paper active, tql-live active, tql-daily.timer active  
Live logger command: `/home/ubuntu/tql/.venv/bin/python scripts/log_kalshi_live.py --minutes 1440 --interval 10`  
Live polling gap (median seconds between a match's rows, latest day): 10

Tests (pass): `530 passed, 7 skipped in 84.62s (0:01:24)`

## Problems

- none

## Live score log (last 7 days)

| day | rows | matches |
|---|---|---|
| 2026-11-24 | 73208 | 91 |
| 2026-11-25 | 50848 | 48 |
| 2026-11-26 | 24452 | 38 |
| 2026-11-27 | 23403 | 34 |
| 2026-11-28 | 11697 | 17 |
| 2026-11-29 | 41230 | 75 |
| 2026-11-30 | 136 | 2 |

## Registered forward tests (paper)

| test | status | settled / needed | cents per contract | 95% range | note |
|---|---|---|---|---|---|
| inplay_breaker_2026-11-18 | running | 0 / 300 |  |  | 0 scored; other tours 82 |
| inplay_fade_2026-11-18 | running | 219 / 300 | -3.357 | [-8.532, 2.213] | 219 scored |
| inplay_maker_2026-11-19 | running | 211 / 300 | -1.828 | [-3.531, -0.17] | 211 scored matches; -1.828c per contract |
| inplay_serve_out_2026-11-18 | running | 0 / 300 |  |  | 0 scored; other tours 165 |
| kalshi_blend_2026-11-04 | running | 11 / 300 | -1.359 | [-2.98, 0.083] | P&L -5.045c on 11 settled; 5 of 11 clear on signals alone |
| longshot_2026-11-03 | FAIL | 329 / 300 | -0.559 | [-4.331, 2.649] | favourite won 0.8784 |
| season_end_2026-11-03 | running | 68 / 300 | 2.695 | [-8.178, 13.296] | favourite won 0.5 |
| wall_2026-11-21 | running | 50 / 300 | -1.14 | [-1.947, -0.189] | beat the close 0.44; P&L 1.25c |

## Paper market-making (settled markets)

| setting | markets | contracts | held $ | held after fee $ | marked $ |
|---|---|---|---|---|---|
| 0.03 | 2802 | 11830 | -340.09 | -340.09 | -364.72 |
| 0.05 | 2802 | 3757 | -292.68 | -292.68 | -260.94 |
| join | 2802 | 348756 | -4188.85 | -4188.85 | -1140.59 |

run_failures.log: 1 lines

Settle output:
```
h=0.03: markets 2802, contracts 11830, marked $-364.72, held $-340.09
h=0.05: markets 2802, contracts 3757, marked $-260.94, held $-292.68
h=join: markets 2802, contracts 348756, marked $-1140.59, held $-4188.85
```
