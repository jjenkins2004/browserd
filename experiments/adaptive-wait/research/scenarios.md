# Where the numbers in connections.json come from

Units: ms and bytes per ms (1 Mbps = 125 bytes per ms). `bad_speed` and `bad_loss` are the values during a bad
spell, not factors; `bad_round_trip` is a factor. `freezes` is a count per ms. Speeds are download only.

Marks: **M** measured, taken as read from the source. **D** derived from a measurement by the step given. **J** my
judgment; no source gives it. **1** rests on one weak source (old, a different setting, or only a search-result
excerpt). Most values are J. The five connections are plausible and ordered correctly, but they are not
measurements of five real networks.

## What the rows produce

Round trips including bad spells and freezes, 300,000 draws per row, idle line, no queue of the page's own.

| connection | p50 | p75 | p90 | p95 | p99 | Mbps good / bad | mean loss | time in bad spell | time frozen | freeze p50 / p95 |
|---|---|---|---|---|---|---|---|---|---|---|
| fast fibre, good Wi-Fi | 12 | 15 | 18 | 20 | 24 | 400 / none | 0.05% | 0% | 0.02% | 250 / 670 |
| ordinary home Wi-Fi | 20 | 28 | 39 | 49 | 104 | 150 / 20 | 0.23% | 3% | 0.12% | 300 / 800 |
| busy cafe, hotel, campus | 36 | 62 | 116 | 176 | 352 | 20 / 3.2 | 1.4% | 14% | 0.75% | 350 / 1,110 |
| weak Wi-Fi signal | 34 | 60 | 133 | 226 | 642 | 10 / 1 | 3.3% | 13% | 2.3% | 500 / 1,860 |
| moving: train or hotspot | 74 | 131 | 316 | 607 | 4,226 | 7.6 / 0.8 | 1.0% | 12% | 4.1% | 1,500 / 7,770 |

## Each value

| field | fibre | home | busy | weak | moving |
|---|---|---|---|---|---|
| round_trip | 12 M [ookla-us], [fcc] | 20 D [fcc], [wifiseer] | 32 D,1 [wily] | 30 J | 65 D [ookla-train] |
| spread | 0.3 J | 0.45 D [wifiseer] | 0.6 D,1 [wily] | 0.6 J | 0.6 D,1 [rail] |
| speed | 50,000 D [fcc] | 18,750 J, under [ookla-us] | 2,500 J, between [ctcp] and [airport] | 1,250 D,1 [car] | 950 M [ookla-train] |
| loss | 0.0005 J, under [fcc] | 0.002 J, under [fcc] | 0.01 J | 0.015 J | 0.005 J |
| good_spell | none, J | 300,000 J | 60,000 J | 20,000 J | 30,000 D,1 [rail] |
| bad_spell | none, J | 10,000 J | 10,000 J | 3,000 J | 4,000 J |
| bad_round_trip | 1 | 4 J | 4 D,1 [wily] | 5 J | 5 D,1 [rail] |
| bad_speed | same as speed | 2,500 J | 400 J, near [ctcp] | 125 J | 100 J |
| bad_loss | same as loss | 0.01 J | 0.04 D,1 [ctcp] | 0.15 D,1 [car] | 0.05 J |
| freezes | 1 per 20 min J | 1 per 5 min J, inside [blade] | 1 per min D [wifiseer] | 2 per min J | 1 per min J |
| freeze | 250 J, over the 200 of [blade] | 300 J, same | 350 J | 500 J | 1,500 J |
| freeze_spread | 0.6 D [blade] | 0.6 D [blade] | 0.7 J | 0.8 J | 1.0 D,1 [rail] |
| lost | 0.0005 J | 0.001 J | 0.005 J | 0.01 J | 0.02 J |

The sixth row, "overloaded computer", is the home row with three values changed. `round_trip` 100 and `spread` 0.8 were
set from 13 answers in browserd's own records of 15 minutes when the Mac it ran on was overloaded (median 242 ms, 89 ms
otherwise). `work` 3, how many times longer the page's own work takes, comes from the same 15 minutes: 82 ms from an
answer to the next change, 29 ms otherwise. Thirteen answers are a hint, not a measurement.

## The evidence, by connection

**Fast fibre, good Wi-Fi.** The FCC measured idle round trips of 7 to 14 ms on fibre and 12 to 24 ms on cable, wired,
to the nearest test server, and weighted mean advertised fibre speeds of 586 Mbps down and 528 up (2022). Ookla's US
median for fixed lines is 327 Mbps down, 86 up and 12 ms (November 2026). I took 400 Mbps because Wi-Fi rarely carries
the full line.

**Ordinary home Wi-Fi.** The Wi-Fi hop itself was measured on a large, well-run campus: about 3 ms at the median, 20 ms
at p90, 250 ms at p99. Adding that to a cable line gives the 20 ms and the spread. A study of 200 home access points
found the wired part under 200 ms even at the 99.99th percentile, while the total could pass 1,000 ms once Wi-Fi was
included; 86% of video stalls came with at least one 200 ms gap in which nothing was delivered. That supports rare
freezes of a few hundred ms. Its text gives no freezes per minute, so the rate is mine.

**Busy cafe, hotel or campus.** One study reports more than half of packets waiting over 20 ms on the Wi-Fi hop and 10%
over 100 ms; on a 15 ms line that is about 35 and 115 ms, which the row reproduces (36 and 116). In Boston food courts,
coffee shops and hotel lobbies, mean loss was about 4% and ordinary TCP averaged about 0.3 Mbps, but that was around
2012, during bulk downloads. US airport Wi-Fi now averages 101 Mbps. The 20 Mbps between them is a guess.

**Weak Wi-Fi signal.** The least supported row: I found no measurement of a still laptop far from its access point. The
nearest is cars passing roadside Wi-Fi, where downloads averaged 3.7 Mbps on 2.4 GHz and 10.3 on 5 GHz, and between 13%
and 82% of connections, by city, lost over 5% of packets, some over 20%. That is harsher than sitting still. The campus
study found signal strength mattered little to delay between -85 and -45 dBm, so "weak" here means weaker than that, or
weak and crowded.

**Moving: train Wi-Fi or hotspot.** Ookla's median for train Wi-Fi across European countries is 7.59 Mbps (0.41 in the
Netherlands, 64.58 in Sweden); median latency was 40 ms in Ireland, 62 in South Korea and 83 in Japan. On Chinese
high-speed rail over LTE the round trip during a download had medians of 141 to 149 ms and p95 of 798 to 1,492 ms with
one TCP variant, and far worse with the other. The row's p95 is 8.2 times its median; that study's is 5.6 to 10. Cell
handovers came every 13.7 s at 300 km/h, about 29 s at 140 km/h, which I used as the good spell although not every
handover is a bad spell. The worst handovers cut the connection for over 10 s.

## Why these five

A phone hotspot standing still in good coverage (US mobile median 204 Mbps down, 10 up, 27 ms) loads pages much
like home Wi-Fi, so only the moving case needs its own row. Nothing I read ranks how often laptop users meet each one,
so whether these are the most typical five is itself judgment.

## Cross-check

- Chrome's field data disagrees with the two home rows. Across 40,170 sites, the p75 desktop round trip has a median of
  92 ms, and even the best tenth of sites are at 60 ms or less [crux]. Rows 1 and 2 give 15 and 28 ms. Chrome's figure
  is its own estimate and covers all users, countries and server distances; mine assumes a server nearby. For sites
  without one, the home rows could be 2 to 5 times too fast.
- Lighthouse uses 40 ms and 10 Mbps for desktop, and 150 ms, 1.6 Mbps down and 750 Kbps up for mobile, with no packet
  loss [lighthouse]. It says the mobile preset stands for about the 85th percentile mobile connection and equals
  WebPageTest's "Mobile 3G - Fast". Those are steady lines: no loss, spells or freezes. I did not check the WebPageTest
  or Chrome DevTools presets at their own source.

## Not found

- The share of requests that never get an answer, for any of the five. Cloudflare reports about 20% of new TCP
  connections reset or timed out early, but that counts bots and scanners, so I did not use it. All `lost` values are J.
- How long good and bad spells last on Wi-Fi. All J.
- Loss as TCP sees it on modern Wi-Fi at home.
- Jitter as its own figure; the spread stands in for it.
- Not searched: RIPE Atlas, M-Lab and Opensignal data, and in-flight Wi-Fi. A study of user traffic in real homes
  [homes] and a coffee-shop study [mptcp] looked useful, but I could not read their numbers from the PDFs.

## How far off they could be

| | likely error |
|---|---|
| round_trip, spread | within 2 times; home rows up to 5 times for distant servers |
| speed | within 2 times for fibre and home, 5 times for the rest (real places differ by 100 times) |
| loss, bad_loss | 3 to 5 times |
| good_spell, bad_spell, freezes | 5 to 10 times |
| freeze | 2 to 3 times |
| lost | 10 times |

A conclusion that holds only for the exact spell, freeze or lost values should not be trusted. Rerun with those three
divided and multiplied by 3, and `lost` by 10.

## Sources

- [ookla-us] https://www.speedtest.net/global-index/united-states
- [ookla-train] https://www.ookla.com/articles/train-wifi-2025
- [airport] https://rcrwireless.com/20251217/test-measurement/cellular-beats-wi-fi-in-most-us-airports-ookla-report (search-result excerpt only)
- [fcc] https://www.fcc.gov/reports-research/reports/measuring-broadband-america/measuring-fixed-broadband-thirteenth-report
- [wifiseer] https://zmy.io/files/mobisys16-WiFiSeer.pdf (Tsinghua campus, 2016)
- [wily] https://1989chenguo.github.io/Publications/WiLy-INFOCOM16.pdf (search-result excerpt only, 2016)
- [blade] https://arxiv.org/html/2603.16119v1 (cloud gaming users, 2024 data)
- [ctcp] https://arxiv.org/html/1212.2291v3 (Boston public Wi-Fi, paper dated 2013)
- [car] https://theses.hal.science/tel-03924437/file/YANG_Furong_these_2022.pdf (cars passing roadside Wi-Fi)
- [rail] https://arxiv.org/html/1812.04823v1 (LTE on trains at 300 to 350 km/h, 2018; the 13.7 s is from its search excerpt)
- [crux] https://treo.sh/rtt (Chrome UX Report, October 2026 list)
- [lighthouse] https://github.com/GoogleChrome/lighthouse/blob/main/docs/throttling.md
- [cloudflare] https://blog.cloudflare.com/tcp-resets-timeouts
- [homes] https://inria.hal.science/hal-01100675/document (not read)
- [mptcp] https://conferences.sigcomm.org/imc/2013/papers/imc231-chenA.pdf (one page seen, no figures used)
