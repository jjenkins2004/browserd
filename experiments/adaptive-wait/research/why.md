# Why requests on one page differ on bad Wi-Fi

Labels used throughout: **measured** = a number the source measured; **spec** = a value set by a standard or source code;
**derived** = arithmetic on a measured number; **judgment** = a choice with no source.

## The short answer

1. All requests share one radio, so delay, droughts (moments when nothing is delivered) and outages hit everything in the
   air at that moment. A request sent half a second later can miss them completely. That is the "comes and goes".
2. Packet loss is a lottery on top. It hits one request, or every request on the same connection, and costs a timer
   (about 0.2 s, 1 s, doubling), not a few milliseconds. That is the "one slow request among fast ones".
3. Requests pay per round trip. The first request to a host pays 3 to 4 round trips, a reused connection pays 1, and a
   cache hit pays 0, so the same bad moment costs them different amounts.
4. Server time does not change, so a slow API call grows by a small ratio and a fast one by a large ratio.

### What makes one request slow while its neighbour is fast

"How often" is per small request on a reused connection unless it says otherwise. Those figures come from a simulation of
20,000 requests fitted to S1 ("ordinary") and S2 ("busy"); they are not measured. `../network.py` is a simpler model.

| Cause | Hits | Extra time | How often |
|---|---|---|---|
| Lost packet, HTTP/1.1 or HTTP/3 | One request | 200-300 ms, then about 600, 1400 as the timer doubles; about 1 round trip (40-130 ms) if later packets reveal the loss | 1.0% ordinary, 4.2% busy. Measured: 6.1% of Google responses saw loss, all networks (S10) |
| Lost packet, HTTP/2 | Every request in flight to that host | Same | Same chance per request, but one loss slows them all |
| First request to a host | That request, and those waiting for its connection | 3 extra round trips of added delay: about 10 ms ordinary, 55 ms busy, 270 ms in a busy bad spell | Every new host |
| Lost set-up packet | Same | 250 ms on TCP in Chrome, 1000 ms on QUIC | Per new host: 0.6% ordinary, 2.6% busy |
| Waiting behind a large download | Every request arriving after it, any host | Its size over the bandwidth: 120 KB is 100 ms at 10 Mbps, 480 ms at 2 Mbps | Whenever a large file is arriving |
| Drought | Every request in the air; one sent 0.5 s later can escape | 200-350 ms, sometimes over 1000 | 0.25 a minute ordinary, 4 a minute busy; so about 0.2% and 3% of requests |
| Bad spell | Every request, for seconds | 40-90 ms median per round trip, 10% above about 210-290 ms | 10% of the time ordinary, 20% busy |
| Outage or roaming | Every request | 1000-16000 ms, or never answered | Only when moving or at the edge of coverage |

## Each mechanism

S-numbers point to the list under Sources.

| Mechanism | Which requests | Neighbours together? | Typical size and frequency |
|---|---|---|---|
| Added latency on the Wi-Fi hop | All; small API calls suffer most relative to their size | Together (same moment) | Campus, all devices: 3 / 20 / 250 ms at the 50th / 90th / 99th percentile (S1). Busier campus sample: over 50% of TCP packets above 20 ms, over 10% above 100 ms (S2) |
| Lower bandwidth | Large scripts and images; small calls only when queued behind them | Together, through the queue | One client alone 40+ Mbps; with 3 competing flows 5-10 Mbps for 79% of the time (S3, table 4). Available bandwidth can drop 10x at the 99th percentile (S4) |
| Connection set-up | First request to a host only; not reused connections, not cache | Together for requests waiting on that connection | DNS 1 + TCP 1 + TLS 1.3 1 = 3 extra round trips; QUIC joins TCP and TLS into 1. 88% of Google's desktop QUIC connections used 0 (S5) |
| Link-layer retries | All | Together | Median 24.9% of frames retried, 56.7% at the 90th percentile, in home test measurements (S6). Shows up as delay, not loss |
| Contention droughts (AP cannot get the channel) | All in the air | Together | 200 ms or more with zero packets. Stalled video frames: 0.08% with 2 APs nearby, 1.34% with 8 or more. Above 80% contention, 74.5x likelier than below 20% (S3) |
| Loss that survives the retries | Random; more packets, more risk | HTTP/2: every request on that connection. HTTP/1.1: that connection only. HTTP/3: only the streams in the lost packets | 2.7% of ordinary-priority packets lost after all retries, enterprise 802.11ac (S7). 1.97% average on the stronger link of 61 calls (S8) |
| Loss in the middle of a response | Large responses | As above | About 1 round trip (fast retransmit) |
| Loss at the tail, or of a small request | Small API calls, last packets of any response | As above | A timer: Linux floor 200 ms, doubling (S9). Google: 77% of losses repaired by timeout, median timeout 6x the round trip, lossy flows 5x longer (S10) |
| Loss during set-up | First request to a host | Waiting requests together | 1 s, then doubling (S11, S12). Chrome starts a second TCP attempt after 250 ms if the host has no connection (S13) |
| Bufferbloat (full queue at the AP) | All, small calls relatively most | Together, for as long as the big transfer lasts | Several hundred ms with a default FIFO queue; slow station still over 200 ms median with FQ-CoDel, fast ones about 35 ms (S14) |
| Weak signal, rate drop | All; large most | Together | Below -70 dBm with low rates and high loss caused 51.6% of "very poor" time in one building (S6) |
| Power save | Response that arrives after the radio dozed | Independent-ish | Up to one beacon, about 100 ms. Radio stays awake about 200 ms (Android) or 100 ms (iPhone) (S1) |
| Roaming or leaving coverage | All in flight | Together | Wi-Fi to private cellular: 1 to 16 s on a video call, 1 to 3 s on a shopping app (S15) |
| Server time | Each request its own | Independent | Unchanged: keep it from the recording |
| Never answered | All in flight when the network changes; any request whose page gives up | Together at a network change | No Wi-Fi figure found. Chrome's own TCP connect limit is 4 minutes (S13) |

### How long the good and bad spells last

There are three time scales, and they need separate handling.

- **Tenths of a second.** The only Gilbert-Elliott fit on Wi-Fi I found (S16, table I and II): one 128-byte packet every
  100 ms, strong signal, several work days, "bad" = later than a limit. No packet was actually lost.

  | Link, limit | p (good to bad) | r (bad to good) | Time bad | Mean good run | Mean bad run | Correlation at 100 ms (1-p-r) |
  |---|---|---|---|---|---|---|
  | Wi-Fi, 38.25 ms | 0.0516 | 0.947 | 5.2% | 1.9 s | 0.11 s | 0.00 |
  | Wi-Fi, 92.9 ms | 0.00395 | 0.775 | 0.51% | 25 s | 0.13 s | 0.22 |
  | LTE, 38.25 ms | 0.0179 | 0.258 | 6.5% | 5.6 s | 0.39 s | 0.72 |

  p and r are measured; the other columns are derived. On a strong link a delay spike is over within about 0.1 s.
- **Seconds.** Loss looks independent below about 0.1 s; the bursty links stay correlated for at least 1 s, and most links
  are not bursty (S17, outdoor 802.11b). Loss on indoor Wi-Fi is still correlated 400 ms later (S8). In 2-minute calls the
  worst 5 s window lost 37% at the 90th percentile (S8). In a second set, 35.9 of the 44.3 packets lost per call fell in
  bursts of two or more (S8).
- **Minutes.** 75% of campus devices had at least one episode a week averaging over 20 ms for more than a minute (S1).
  Homes: performance poor 2.1% of active time; microwave interference 1 to 20 minutes a day (S6).

No measured distribution of spell length in the seconds range was found.

## Sources

| | Source | What was used | Kind |
|---|---|---|---|
| S1 | WiFiSeer, MobiSys 2016, https://zmy.io/files/mobisys16-WiFiSeer.pdf | 3 / 20 / 250 ms; 75% of devices over a minute; radio awake times; 100 ms beacon | measured (awake times cited there from others) |
| S2 | Pei, INFOCOM 2016, https://ieeexplore.ieee.org/document/7524396/ (abstract only) | over 50% above 20 ms, over 10% above 100 ms; 47 APs, two months | measured |
| S3 | BLADE, 2026, https://arxiv.org/html/2603.16119v1 | droughts, stall rate by AP count, bandwidth under contention | measured (field; table 4 is a test with competing flows) |
| S4 | Zhuge, SIGCOMM 2022, https://zilimeng.com/papers/zhuge-sigcomm22.pdf | 10x drop at the 99th percentile; wireless 99th percentile round trip over 400 ms | measured |
| S5 | QUIC, SIGCOMM 2017, https://static.googleusercontent.com/media/research.google.com/en//pubs/archive/46403.pdf | 88% 0-RTT; retransmission rate 0 / 2 / 8 / 18% at the 50th / 80th / 90th / 95th percentile | measured, all networks |
| S6 | Patro, MobiCom 2013, https://pages.cs.wisc.edu/~patro/papers/wise_mobicom2013.pdf and slides https://pages.cs.wisc.edu/~patro/papers/mobicom_wise_slides.pdf | 2.1% poor; retries; causes; 1 to 20 minutes a day | measured |
| S7 | Meraki, IMC 2017, https://conferences.sigcomm.org/imc/2017/papers/imc17-final203.pdf | 2.7% loss after retries (3.0% all classes); a tail above 400 ms from clients that stop responding | measured |
| S8 | DiversiFi, CoNEXT 2015, https://www.microsoft.com/en-us/research/wp-content/uploads/2016/02/DiversiFi.pdf | loss bursts, 5 s windows, correlation at 400 ms | measured |
| S9 | https://pracucci.com/linux-tcp-rto-min-max-and-tcp-retries2.html | Linux timer 200 ms to 120 s; gives up after about 924.6 s | spec (kernel constants, second-hand) |
| S10 | Flach, SIGCOMM 2013, https://research.google.com/pubs/archive/41217.pdf | 6.1% of responses saw loss; 77% by timeout; 6x; 5x; probes cut timeouts 14% | measured, all networks, 2013 |
| S11 | RFC 6298, https://www.rfc-editor.org/rfc/rfc6298.txt | first timer 1 s, doubling | spec |
| S12 | RFC 9002, https://www.rfc-editor.org/rfc/rfc9002.txt | QUIC timer = round trip + 4x variation + ack delay, no 200 ms floor; 1 s at the start | spec |
| S13 | Chromium, https://chromium.googlesource.com/chromium/src/+/main/net/socket/client_socket_pool.h , .../transport_client_socket_pool.cc , .../transport_connect_job.cc | 250 ms second attempt; 4 minute connect limit | spec (source code) |
| S14 | Ending the Anomaly, 2017, https://arxiv.org/html/1703.00064v2 | latency under load by queue type | measured (testbed) |
| S15 | https://arxiv.org/html/2312.15108v1 | 1 to 16 s switch | measured (a few phones) |
| S16 | Nielsen, 2019, https://ar5iv.labs.arxiv.org/html/1909.03875 | Gilbert-Elliott p and r | measured |
| S17 | Roofnet, SIGCOMM 2004, https://www.cs.princeton.edu/courses/archive/spring17/cos598A/papers/roofnet04.pdf | independent under 0.1 s, correlated past 1 s on bursty links | measured (outdoor 802.11b, no retries) |

Also read:

- Head-of-line blocking, https://calendar.perfplanet.com/2020/head-of-line-blocking-in-quic-and-http-3-the-details/ :
  the rule for which requests stall together, and the author's view that HTTP/3's gain from it is small in practice.
- https://blog.cloudflare.com/http-3-vs-http-2 : first byte 176 ms on HTTP/3 against 201 ms on HTTP/2 (measured, 2020).
- https://hpbn.co/primer-on-web-performance/ : going from 5 to 10 Mbps cut page load by 5%, while load time fell steadily
  with every 20 ms of latency removed (measured by Belshe, quoted there).
- Tail loss probe, https://www.rfc-editor.org/rfc/rfc8985.txt : probe after 2 round trips (spec).
- https://arxiv.org/abs/1701.02528 : 33% of attempts to join a Wi-Fi AP failed (measured, 5 million users; abstract only).

Derived drought rate: 60 frames a second and about 12 frames stalled per drought (my assumption) turn S3's 0.08% and
1.34% into about 0.25 and 4 droughts a minute.

## Not found

- A measured distribution of good and bad spell lengths between 1 s and 1 minute on modern Wi-Fi.
- Gilbert-Elliott parameters for a weak or busy Wi-Fi link. The one fit is for a strong link and for lateness, not loss.
- The share of browser requests that never get an answer on Wi-Fi. Google's error-logging paper says only that over 90%
  of requests succeed, https://www.usenix.org/system/files/nsdi20-paper-burnett.pdf .
- A measured AP-to-AP roaming time. Vendor blogs in the search results claim 50 to 100 ms with fast roaming; not opened.
- The timers macOS uses for lost requests, and DNS retry timers. The Linux and RFC values stand in for both.
- Not looked for: typical response sizes by type.
