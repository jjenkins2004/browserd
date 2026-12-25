# When to stop waiting for a request: what tested systems do

The formulas tried here are in [../formulas/](../formulas/).

## Read on 2026-12-24

From the source, or from the package's installed copy.

| System | Formula and constants | Why those constants | No data yet | Outliers | Sudden change for the worse | Evidence |
|---|---|---|---|---|---|---|
| TCP, [RFC 6298](https://www.rfc-editor.org/rfc/rfc6298.txt) | limit = mean + 4 × deviation. mean moves 1/8 of the way to each new sample, deviation 1/4. Minimum 1 s; a maximum, if set, at least 60 s | A large minimum avoids resending too early | 1 s. After the first sample R: mean R, deviation R/2, so 3R | Smoothing; samples from resent packets are not used | Doubles after each expiry | Appendix A: over 97.5% of connections had a round trip under 1 s; about 2% resent in the handshake |
| Linux TCP, [tcp.h](https://raw.githubusercontent.com/torvalds/linux/master/include/net/tcp.h), [tcp_input.c](https://raw.githubusercontent.com/torvalds/linux/master/net/ipv4/tcp_input.c) | As above, but the deviation part is at least 200 ms; maximum 120 s | The source comments call the classic formula "very broken": it raises the limit when times fall | 1 s | When times fall, the deviation learns 8 times more slowly | The deviation rises at once and decays slowly | None in the source |
| RACK-TLP, [RFC 8985](https://www.rfc-editor.org/rfc/rfc8985.txt) | A packet is lost if one sent **later** was answered and round trip + (shortest round trip / 4) has passed. Probe after 2 × mean | 1 × mean would fire too often on normal variation; 1/4 was already used in Linux and "worked reasonably well" | Probe after 1 s | The extra window grows when early calls are detected | Judges by order, so if everything slows together nothing is called lost | The RFC's own design target: false recoveries under 7% |
| QUIC, [RFC 9002](https://www.rfc-editor.org/rfc/rfc9002.txt) | Probe: mean + max(4 × deviation, 1 ms) + the peer's maximum delay. Loss: 9/8 × max(mean, latest) | 9/8 "works well" in QUIC experience; TCP uses 5/4 | Round trip 333 ms, which makes the first probe 1 s | max(mean, latest) | The latest sample counts at once; the probe time doubles after each expiry | Experience only |
| Chrome's network quality estimator, [rule](https://raw.githubusercontent.com/chromium/chromium/main/net/nqe/network_quality_estimator.cc), [constants](https://raw.githubusercontent.com/chromium/chromium/main/net/nqe/network_quality_estimator_params.cc), [minimums](https://raw.githubusercontent.com/chromium/chromium/main/net/nqe/network_quality_estimator_params.h) | **An answer time counts as a hanging request** if it is over 500 ms, and at least 6 × the usual answer time, and at least 8 × the round trip (once there are 5 round trips). A second pair of constants: 5 × the usual answer time and at least 3,000 ms | Not explained in the source | Per connection type: Wi-Fi 116 ms, Ethernet 90, 4G 137, 3G 273, 2G 1,726. Also reads a saved estimate from earlier use | Percentiles, and hanging requests are left out. Cached answers are not counted | Each sample loses half its weight every 60 s | None in the source. Typical answer times by class: 4G 175 ms, 3G 450, 2G 1,800, slow 2G 3,600 |
| Cassandra speculative retry, [source](https://raw.githubusercontent.com/apache/cassandra/trunk/src/java/org/apache/cassandra/service/reads/PercentileSpeculativeRetryPolicy.java) | Ask a second copy after the table's p99 answer time (percentile adjustable) | Only about 1% of reads trigger it | Keeps the value it had | A percentile ignores size | Follows once slow answers fill the window | None in the source |
| Cassandra failure detector, [source](https://raw.githubusercontent.com/apache/cassandra/trunk/src/java/org/apache/cassandra/gms/FailureDetector.java) | phi = 0.434 × silence / mean gap; down when phi exceeds the threshold. At a threshold of 8 (memory) that is 18.4 × the mean gap. Last 1,000 gaps | An exponential distribution of gaps | Seeds one deliberately long gap (2 gossip rounds): better to err high | Gaps over the maximum are **not recorded**, so it does not learn to accept outages | Silence grows by itself | None in the source |
| hls.js video player, [source](https://raw.githubusercontent.com/video-dev/hls.js/master/src/controller/abr-controller.ts) (part read) | Every 100 ms; considers giving up a segment only after max(expected first-byte time, half the segment's playing time) | "To maintain stable adaptive playback" | Default estimates | Separate estimates for first byte and speed | A timed-out request is fed back in as a slow sample | None in the source |
| Playwright 1.64 alpha (installed copy) | `networkidle`: 0 open requests for 500 ms, favicon ignored. Its MCP server: 500 ms, then the requests that the action started, at most 5 s; navigation, at most 10 s | Not explained | Fixed | None: one hanging request uses the full 5 s | None | None |
| Puppeteer and Chrome's own signal (installed copy) | `networkidle0` = Chrome's `networkIdle`; `networkidle2` = `networkAlmostIdle` (up to 2 open, for 500 ms: memory) | Two allowed for long-lived connections (memory) | Fixed | Tolerates 2 hanging requests | None | None |
| Lighthouse (installed copy; [current](https://raw.githubusercontent.com/GoogleChrome/lighthouse/main/core/gather/driver/wait-for-condition.js)) | Up to 2 open requests and no **high-priority main-frame** request, for 1 s (5.25 s without simulated throttling), then 1 s without a long task; at most 45 s | WebSocket and EventSource are "typically long-lived", so not critical | Fixed | By type and priority | None | None |
| chrome-devtools-mcp 1.10.1 (installed copy) | Page still for 100 ms, at most 3 s, both × processor slowdown. Navigation 3 s × network factor: Fast 4G 1, Slow 4G 2.5, Fast 3G 5, Slow 3G 10 | Not explained | Factors apply only to **emulated** slowness | None | None | None |

## From memory, not opened

Check these before quoting them.

| System | What is recalled |
|---|---|
| [The Tail at Scale](https://research.google/pubs/the-tail-at-scale/) | Send a second request after the p95 time: about 5% more load. BigTable example: a 10 ms delay cut p99.9 from 1,800 to 74 ms for 2% more requests |
| [gRPC hedging](https://github.com/grpc/proposal/blob/master/A6-client-retries.md), [Envoy hedging](https://www.envoyproxy.io/docs/envoy/latest/) | Fixed delays set by the operator; not adaptive |
| [Finagle backup requests](https://twitter.github.io/finagle/guide/) | Second request at a percentile set by the extra load allowed (1% extra = p99) over a sliding window |
| [Netflix concurrency limits](https://netflixtechblog.medium.com/performance-under-load-3e6fa9a60581) | Adapts the **number** of requests from best time / current time. No published adaptive timeout formula from Netflix was found |
| [Phi accrual paper](https://dspace.jaist.ac.jp/dspace/bitstream/10119/4784/1/IS-RR-2004-010.pdf), Akka | phi = -log10(chance that an answer still comes), normal distribution. Akka: threshold 8, minimum deviation 100 ms, first estimate 1 s |
| dash.js abandon rule | After 500 ms and 5 samples, gives up if the estimated download exceeds 1.8 × the segment's length |
| Cypress, Selenium | Fixed. Cypress: command 4 s, request 5 s, response 30 s, page 60 s. Selenium: page load 300 s |
| Chrome's page-stability monitor for its own agent | Its files exist in Chromium (`chrome/renderer/actor`); its rule was not read. The most relevant source still unread |

## What this means here

1. **None of the browser tools read here adapts to the measured connection.** The network systems do, and Chrome has a rule for this exact case.
2. **The minimum decides the result on fast internet.** Answers there are far quicker than any safe limit. The adaptive part mainly has to lengthen the limit on slow internet.
3. **A slow server looks like a dead request.** A search that takes 2.5 s on fast fibre is cut by any limit under 2.5 s, however good the network estimate. So a minimum of 2 s is a better start than Chrome's 500 ms.
4. **Learn only from finished requests and you learn too short.** Early on, only the fastest have finished.
