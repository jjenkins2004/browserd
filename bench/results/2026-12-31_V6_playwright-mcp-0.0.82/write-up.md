# playwright-mcp-0.0.82, benchmark V6, 2026-12-31

40 web tasks ([what each one asks](../../suites/everyday/)), 3 runs of each on Haiku 5.5, Sonnet 5.6, Opus 5.6: 360 runs.
[results.json](results.json) has every run step by step.

| Model | When | Benchmark's commit | Passed | Spent |
| --- | --- | --- | --: | --: |
| Haiku 5.5 | 07:28 to 08:41 | `f1c24c6` | 105 of 120 | $2.12 |
| Sonnet 5.6 | 01:29 to 02:19, 13:38 to 14:01 | `1a0357d`, `f1c24c6` | 117 of 120 | $17.47 |
| Opus 5.6 | 15:15 to 15:46 | `1efe817` | 120 of 120 | $33.49 |

Spent is at list prices. The times are Pacific Standard Time.

- **What it is:** Playwright MCP, Microsoft's browser tool for agents
- **Machine:** a PC with Windows 11 Home, AMD Ryzen 7 5800XT, 48 GB. Claude Code 2.1.358, Chrome 159.0.8154.113
- **How it ran:** 33 tasks ran on a saved copy of their sites and 7 in the real apps of a test account. Runs set aside
  and done again: 0. On Haiku and Sonnet three of the saved ones ran at once, and the real ones after them. On Opus
  four ran at once, with the real ones beside them. How long the models think was left at Claude Code's default

## What went wrong

- **The Sonnet batch stopped at 02:19 with 21 runs to go,** all in the real apps: a fault of the benchmark had signed
  the test account out. They ran from 13:38, with the fault mended.
- **One Sonnet run hung:** `research-lookup-12`, run 2. Its `browser_evaluate` call at second 15 never came back, and
  the run was ended at the limit of 900 seconds. What it cost is not known, so Spent lacks it.

A task has 3 to 11 lines, the things that must be right at its end, and a run passes when it meets them all.
These runs did not:

| Model | Run | Lines met |
| --- | --- | --: |
| Haiku 5.5 | account-chores-04-r1 | 4 of 5 |
| Haiku 5.5 | account-chores-04-r3 | 4 of 5 |
| Haiku 5.5 | catalog-to-draft-05-r2 | 6 of 8 |
| Haiku 5.5 | listings-filter-07-r1 | 4 of 5 |
| Haiku 5.5 | listings-filter-07-r3 | 4 of 5 |
| Haiku 5.5 | long-forms-01-r1 | 10 of 11 |
| Haiku 5.5 | long-forms-01-r2 | 10 of 11 |
| Haiku 5.5 | long-forms-01-r3 | 10 of 11 |
| Haiku 5.5 | price-compare-03-r1 | 3 of 6 |
| Haiku 5.5 | price-compare-07-r3 | 6 of 7 |
| Haiku 5.5 | shop-filter-07-r3 | 6 of 8 |
| Haiku 5.5 | social-read-draft-05-r1 | 2 of 3 |
| Haiku 5.5 | summarize-media-04-r1 | 8 of 9 |
| Haiku 5.5 | travel-search-07-r2 | 3 of 5 |
| Haiku 5.5 | travel-search-07-r3 | 3 of 5 |
| Sonnet 5.6 | job-search-06-r1 | 1 of 4 |
| Sonnet 5.6 | research-lookup-12-r2 | 0 of 6, timed out |
| Sonnet 5.6 | shop-filter-04-r2 | 5 of 7 |

## Each run

Its seconds and its cost in cents, with ✗ if it failed. Under them, where the seconds went: to the agent, which thinks
and writes, and to its tool calls, while it waited for their answers.

### Haiku 5.5

| Task | Run 1 | Run 2 | Run 3 |
| --- | --: | --: | --: |
| account-chores-02 | 95s · 1.41¢<br><sub>agent 26 · tools 69</sub> | 25s · 0.74¢<br><sub>agent 14 · tools 11</sub> | 24s · 0.76¢<br><sub>agent 17 · tools 7</sub> |
| account-chores-04 | **✗ 37s · 1.11¢**<br><sub>agent 27 · tools 10</sub> | 164s · 1.80¢<br><sub>agent 39 · tools 125</sub> | **✗ 138s · 1.19¢**<br><sub>agent 30 · tools 108</sub> |
| app-qa-01 | 25s · 0.90¢<br><sub>agent 18 · tools 7</sub> | 28s · 0.85¢<br><sub>agent 20 · tools 8</sub> | 20s · 0.65¢<br><sub>agent 13 · tools 7</sub> |
| calendar-02 | 39s · 1.16¢<br><sub>agent 21 · tools 18</sub> | 25s · 1.18¢<br><sub>agent 15 · tools 10</sub> | 29s · 0.92¢<br><sub>agent 15 · tools 14</sub> |
| catalog-to-draft-05 | 108s · 1.37¢<br><sub>agent 36 · tools 72</sub> | **✗ 67s · 1.02¢**<br><sub>agent 29 · tools 38</sub> | 116s · 1.56¢<br><sub>agent 50 · tools 66</sub> |
| collect-rows-03 | 31s · 1.26¢<br><sub>agent 24 · tools 7</sub> | 46s · 1.36¢<br><sub>agent 34 · tools 12</sub> | 69s · 0.69¢<br><sub>agent 24 · tools 45</sub> |
| coursework-03 | 40s · 1.66¢<br><sub>agent 23 · tools 17</sub> | 14s · 1.11¢<br><sub>agent 10 · tools 4</sub> | 17s · 1.09¢<br><sub>agent 11 · tools 6</sub> |
| coursework-07 | 20s · 0.63¢<br><sub>agent 12 · tools 8</sub> | 38s · 1.08¢<br><sub>agent 27 · tools 11</sub> | 22s · 0.84¢<br><sub>agent 14 · tools 8</sub> |
| dashboards-02 | 104s · 0.90¢<br><sub>agent 27 · tools 77</sub> | 39s · 0.95¢<br><sub>agent 17 · tools 22</sub> | 55s · 1.00¢<br><sub>agent 20 · tools 35</sub> |
| docs-sheets-05 | 17s · 0.59¢<br><sub>agent 15 · tools 2</sub> | 19s · 0.42¢<br><sub>agent 10 · tools 9</sub> | 35s · 0.66¢<br><sub>agent 17 · tools 18</sub> |
| docs-sheets-06 | 55s · 2.25¢<br><sub>agent 38 · tools 17</sub> | 91s · 2.29¢<br><sub>agent 45 · tools 46</sub> | 40s · 1.30¢<br><sub>agent 25 · tools 15</sub> |
| email-03 | 152s · 2.02¢<br><sub>agent 41 · tools 111</sub> | 101s · 1.47¢<br><sub>agent 29 · tools 72</sub> | 99s · 1.36¢<br><sub>agent 29 · tools 70</sub> |
| email-08 | 51s · 0.80¢<br><sub>agent 25 · tools 26</sub> | 75s · 0.88¢<br><sub>agent 28 · tools 47</sub> | 64s · 0.60¢<br><sub>agent 21 · tools 43</sub> |
| grocery-cart-03 | 144s · 3.86¢<br><sub>agent 58 · tools 86</sub> | 118s · 2.34¢<br><sub>agent 42 · tools 76</sub> | 172s · 3.65¢<br><sub>agent 54 · tools 118</sub> |
| job-apply-04 | 34s · 0.81¢<br><sub>agent 19 · tools 15</sub> | 29s · 0.65¢<br><sub>agent 15 · tools 14</sub> | 31s · 0.74¢<br><sub>agent 20 · tools 11</sub> |
| job-apply-07 | 48s · 1.17¢<br><sub>agent 22 · tools 26</sub> | 47s · 0.98¢<br><sub>agent 17 · tools 30</sub> | 33s · 0.89¢<br><sub>agent 23 · tools 10</sub> |
| job-apply-08 | 78s · 1.73¢<br><sub>agent 29 · tools 49</sub> | 41s · 1.75¢<br><sub>agent 24 · tools 17</sub> | 56s · 1.70¢<br><sub>agent 35 · tools 21</sub> |
| job-search-06 | 19s · 0.56¢<br><sub>agent 11 · tools 8</sub> | 18s · 0.58¢<br><sub>agent 10 · tools 8</sub> | 22s · 0.47¢<br><sub>agent 11 · tools 11</sub> |
| job-search-12 | 108s · 2.35¢<br><sub>agent 55 · tools 53</sub> | 122s · 1.84¢<br><sub>agent 50 · tools 72</sub> | 116s · 2.08¢<br><sub>agent 62 · tools 54</sub> |
| job-search-13 | 167s · 5.45¢<br><sub>agent 73 · tools 94</sub> | 307s · 3.93¢<br><sub>agent 70 · tools 237</sub> | 125s · 3.66¢<br><sub>agent 64 · tools 61</sub> |
| lead-research-01 | 21s · 0.58¢<br><sub>agent 16 · tools 5</sub> | 20s · 0.48¢<br><sub>agent 14 · tools 6</sub> | 19s · 0.42¢<br><sub>agent 15 · tools 4</sub> |
| lead-research-09 | 31s · 1.33¢<br><sub>agent 14 · tools 17</sub> | 36s · 1.03¢<br><sub>agent 17 · tools 19</sub> | 35s · 1.25¢<br><sub>agent 22 · tools 13</sub> |
| listings-filter-07 | **✗ 58s · 1.14¢**<br><sub>agent 28 · tools 30</sub> | 62s · 1.58¢<br><sub>agent 33 · tools 29</sub> | **✗ 90s · 2.02¢**<br><sub>agent 46 · tools 44</sub> |
| long-forms-01 | **✗ 54s · 1.45¢**<br><sub>agent 33 · tools 21</sub> | **✗ 89s · 1.49¢**<br><sub>agent 37 · tools 52</sub> | **✗ 56s · 1.72¢**<br><sub>agent 35 · tools 21</sub> |
| maps-places-01 | 54s · 0.88¢<br><sub>agent 18 · tools 36</sub> | 95s · 1.61¢<br><sub>agent 39 · tools 56</sub> | 59s · 0.98¢<br><sub>agent 21 · tools 38</sub> |
| maps-places-02 | 41s · 1.24¢<br><sub>agent 20 · tools 21</sub> | 38s · 1.01¢<br><sub>agent 16 · tools 22</sub> | 48s · 1.66¢<br><sub>agent 25 · tools 23</sub> |
| price-compare-03 | **✗ 74s · 2.16¢**<br><sub>agent 36 · tools 38</sub> | 191s · 15.57¢<br><sub>agent 100 · tools 91</sub> | 175s · 5.72¢<br><sub>agent 84 · tools 91</sub> |
| price-compare-07 | 463s · 4.00¢<br><sub>agent 67 · tools 396</sub> | 284s · 8.90¢<br><sub>agent 96 · tools 188</sub> | **✗ 179s · 3.76¢**<br><sub>agent 95 · tools 84</sub> |
| research-lookup-01 | 30s · 0.95¢<br><sub>agent 16 · tools 14</sub> | 31s · 1.01¢<br><sub>agent 20 · tools 11</sub> | 27s · 1.01¢<br><sub>agent 16 · tools 11</sub> |
| research-lookup-07 | 34s · 0.37¢<br><sub>agent 28 · tools 6</sub> | 26s · 0.67¢<br><sub>agent 8 · tools 18</sub> | 12s · 0.27¢<br><sub>agent 7 · tools 5</sub> |
| research-lookup-12 | 17s · 0.87¢<br><sub>agent 11 · tools 6</sub> | 15s · 0.83¢<br><sub>agent 10 · tools 5</sub> | 34s · 0.87¢<br><sub>agent 30 · tools 4</sub> |
| shop-filter-04 | 134s · 3.89¢<br><sub>agent 52 · tools 82</sub> | 163s · 2.46¢<br><sub>agent 43 · tools 120</sub> | 151s · 2.32¢<br><sub>agent 40 · tools 111</sub> |
| shop-filter-07 | 117s · 4.65¢<br><sub>agent 63 · tools 54</sub> | 113s · 2.77¢<br><sub>agent 37 · tools 76</sub> | **✗ 71s · 2.52¢**<br><sub>agent 36 · tools 35</sub> |
| social-read-draft-04 | 35s · 1.51¢<br><sub>agent 16 · tools 19</sub> | 33s · 0.39¢<br><sub>agent 12 · tools 21</sub> | 23s · 0.83¢<br><sub>agent 10 · tools 13</sub> |
| social-read-draft-05 | **✗ 55s · 1.05¢**<br><sub>agent 15 · tools 40</sub> | 80s · 1.18¢<br><sub>agent 24 · tools 56</sub> | 58s · 0.92¢<br><sub>agent 27 · tools 31</sub> |
| summarize-media-04 | **✗ 48s · 1.64¢**<br><sub>agent 37 · tools 11</sub> | 41s · 0.82¢<br><sub>agent 29 · tools 12</sub> | 58s · 1.79¢<br><sub>agent 41 · tools 17</sub> |
| travel-search-04 | 30s · 0.63¢<br><sub>agent 16 · tools 14</sub> | 16s · 0.26¢<br><sub>agent 11 · tools 5</sub> | 17s · 0.29¢<br><sub>agent 11 · tools 6</sub> |
| travel-search-07 | 158s · 7.13¢<br><sub>agent 77 · tools 81</sub> | **✗ 106s · 3.05¢**<br><sub>agent 56 · tools 50</sub> | **✗ 111s · 4.28¢**<br><sub>agent 66 · tools 45</sub> |
| web-app-records-05 | 107s · 3.84¢<br><sub>agent 37 · tools 70</sub> | 112s · 3.11¢<br><sub>agent 43 · tools 69</sub> | 119s · 3.28¢<br><sub>agent 46 · tools 73</sub> |
| web-app-records-06 | 55s · 1.36¢<br><sub>agent 23 · tools 32</sub> | 55s · 1.49¢<br><sub>agent 24 · tools 31</sub> | 50s · 1.10¢<br><sub>agent 22 · tools 28</sub> |

### Sonnet 5.6

| Task | Run 1 | Run 2 | Run 3 |
| --- | --: | --: | --: |
| account-chores-02 | 35s · 16.76¢<br><sub>agent 22 · tools 13</sub> | 32s · 12.05¢<br><sub>agent 21 · tools 11</sub> | 65s · 14.30¢<br><sub>agent 26 · tools 39</sub> |
| account-chores-04 | 21s · 12.87¢<br><sub>agent 13 · tools 8</sub> | 22s · 7.37¢<br><sub>agent 13 · tools 9</sub> | 27s · 13.64¢<br><sub>agent 19 · tools 8</sub> |
| app-qa-01 | 10s · 6.55¢<br><sub>agent 8 · tools 2</sub> | 9s · 2.19¢<br><sub>agent 8 · tools 1</sub> | 9s · 1.88¢<br><sub>agent 8 · tools 1</sub> |
| calendar-02 | 54s · 11.81¢<br><sub>agent 21 · tools 33</sub> | 50s · 13.93¢<br><sub>agent 19 · tools 31</sub> | 39s · 16.11¢<br><sub>agent 17 · tools 22</sub> |
| catalog-to-draft-05 | 91s · 13.76¢<br><sub>agent 24 · tools 67</sub> | 121s · 16.48¢<br><sub>agent 36 · tools 85</sub> | 107s · 14.20¢<br><sub>agent 33 · tools 74</sub> |
| collect-rows-03 | 32s · 17.06¢<br><sub>agent 22 · tools 10</sub> | 36s · 13.53¢<br><sub>agent 25 · tools 11</sub> | 32s · 5.59¢<br><sub>agent 21 · tools 11</sub> |
| coursework-03 | 35s · 10.72¢<br><sub>agent 12 · tools 23</sub> | 49s · 12.00¢<br><sub>agent 14 · tools 35</sub> | 31s · 7.65¢<br><sub>agent 12 · tools 19</sub> |
| coursework-07 | 25s · 11.57¢<br><sub>agent 18 · tools 7</sub> | 23s · 12.98¢<br><sub>agent 16 · tools 7</sub> | 22s · 8.65¢<br><sub>agent 15 · tools 7</sub> |
| dashboards-02 | 22s · 9.17¢<br><sub>agent 11 · tools 11</sub> | 31s · 5.83¢<br><sub>agent 10 · tools 21</sub> | 28s · 7.17¢<br><sub>agent 12 · tools 16</sub> |
| docs-sheets-05 | 13s · 4.87¢<br><sub>agent 7 · tools 6</sub> | 14s · 4.42¢<br><sub>agent 7 · tools 7</sub> | 14s · 4.39¢<br><sub>agent 7 · tools 7</sub> |
| docs-sheets-06 | 30s · 9.48¢<br><sub>agent 14 · tools 16</sub> | 34s · 7.42¢<br><sub>agent 12 · tools 22</sub> | 73s · 11.69¢<br><sub>agent 20 · tools 53</sub> |
| email-03 | 91s · 17.82¢<br><sub>agent 29 · tools 62</sub> | 63s · 10.74¢<br><sub>agent 19 · tools 44</sub> | 185s · 14.97¢<br><sub>agent 28 · tools 157</sub> |
| email-08 | 34s · 8.98¢<br><sub>agent 18 · tools 16</sub> | 32s · 8.52¢<br><sub>agent 18 · tools 14</sub> | 32s · 8.30¢<br><sub>agent 19 · tools 13</sub> |
| grocery-cart-03 | 412s · 16.69¢<br><sub>agent 31 · tools 381</sub> | 337s · 21.06¢<br><sub>agent 29 · tools 308</sub> | 331s · 16.26¢<br><sub>agent 33 · tools 298</sub> |
| job-apply-04 | 29s · 13.14¢<br><sub>agent 16 · tools 13</sub> | 35s · 13.73¢<br><sub>agent 20 · tools 15</sub> | 27s · 8.40¢<br><sub>agent 17 · tools 10</sub> |
| job-apply-07 | 37s · 15.29¢<br><sub>agent 25 · tools 12</sub> | 52s · 18.46¢<br><sub>agent 34 · tools 18</sub> | 34s · 13.22¢<br><sub>agent 21 · tools 13</sub> |
| job-apply-08 | 52s · 28.36¢<br><sub>agent 35 · tools 17</sub> | 39s · 23.23¢<br><sub>agent 26 · tools 13</sub> | 69s · 27.17¢<br><sub>agent 49 · tools 20</sub> |
| job-search-06 | **✗ 16s · 9.09¢**<br><sub>agent 9 · tools 7</sub> | 18s · 9.56¢<br><sub>agent 11 · tools 7</sub> | 30s · 11.55¢<br><sub>agent 15 · tools 15</sub> |
| job-search-12 | 60s · 13.08¢<br><sub>agent 30 · tools 30</sub> | 63s · 13.11¢<br><sub>agent 34 · tools 29</sub> | 60s · 12.93¢<br><sub>agent 32 · tools 28</sub> |
| job-search-13 | 94s · 20.85¢<br><sub>agent 32 · tools 62</sub> | 122s · 19.85¢<br><sub>agent 31 · tools 91</sub> | 141s · 44.65¢<br><sub>agent 34 · tools 107</sub> |
| lead-research-01 | 15s · 6.56¢<br><sub>agent 11 · tools 4</sub> | 15s · 5.48¢<br><sub>agent 11 · tools 4</sub> | 16s · 6.69¢<br><sub>agent 12 · tools 4</sub> |
| lead-research-09 | 53s · 10.10¢<br><sub>agent 20 · tools 33</sub> | 45s · 8.31¢<br><sub>agent 19 · tools 26</sub> | 48s · 8.81¢<br><sub>agent 20 · tools 28</sub> |
| listings-filter-07 | 79s · 22.20¢<br><sub>agent 37 · tools 42</sub> | 82s · 22.00¢<br><sub>agent 41 · tools 41</sub> | 71s · 19.96¢<br><sub>agent 37 · tools 34</sub> |
| long-forms-01 | 11s · 3.56¢<br><sub>agent 9 · tools 2</sub> | 11s · 4.04¢<br><sub>agent 9 · tools 2</sub> | 13s · 4.36¢<br><sub>agent 11 · tools 2</sub> |
| maps-places-01 | 255s · 26.70¢<br><sub>agent 44 · tools 211</sub> | 287s · 21.30¢<br><sub>agent 34 · tools 253</sub> | 235s · 27.66¢<br><sub>agent 43 · tools 192</sub> |
| maps-places-02 | 53s · 17.08¢<br><sub>agent 16 · tools 37</sub> | 45s · 14.92¢<br><sub>agent 15 · tools 30</sub> | 47s · 16.98¢<br><sub>agent 15 · tools 32</sub> |
| price-compare-03 | 145s · 38.16¢<br><sub>agent 34 · tools 111</sub> | 149s · 22.77¢<br><sub>agent 39 · tools 110</sub> | 116s · 20.36¢<br><sub>agent 35 · tools 81</sub> |
| price-compare-07 | 101s · 38.09¢<br><sub>agent 41 · tools 60</sub> | 149s · 41.00¢<br><sub>agent 46 · tools 103</sub> | 175s · 44.06¢<br><sub>agent 54 · tools 121</sub> |
| research-lookup-01 | 83s · 11.89¢<br><sub>agent 18 · tools 65</sub> | 65s · 9.08¢<br><sub>agent 17 · tools 48</sub> | 85s · 9.40¢<br><sub>agent 19 · tools 66</sub> |
| research-lookup-07 | 12s · 5.81¢<br><sub>agent 8 · tools 4</sub> | 14s · 5.93¢<br><sub>agent 9 · tools 5</sub> | 13s · 3.34¢<br><sub>agent 7 · tools 6</sub> |
| research-lookup-12 | 12s · 13.94¢<br><sub>agent 9 · tools 3</sub> | **✗ 900s · cost unknown**<br><sub>agent 9 · tools 891</sub> | 16s · 7.12¢<br><sub>agent 11 · tools 5</sub> |
| shop-filter-04 | 112s · 22.45¢<br><sub>agent 42 · tools 70</sub> | **✗ 104s · 20.41¢**<br><sub>agent 40 · tools 64</sub> | 114s · 21.81¢<br><sub>agent 38 · tools 76</sub> |
| shop-filter-07 | 82s · 21.41¢<br><sub>agent 32 · tools 50</sub> | 141s · 23.60¢<br><sub>agent 37 · tools 104</sub> | 95s · 35.59¢<br><sub>agent 34 · tools 61</sub> |
| social-read-draft-04 | 50s · 5.23¢<br><sub>agent 16 · tools 34</sub> | 56s · 5.83¢<br><sub>agent 16 · tools 40</sub> | 44s · 5.80¢<br><sub>agent 16 · tools 28</sub> |
| social-read-draft-05 | 35s · 8.20¢<br><sub>agent 22 · tools 13</sub> | 43s · 10.89¢<br><sub>agent 24 · tools 19</sub> | 27s · 6.63¢<br><sub>agent 17 · tools 10</sub> |
| summarize-media-04 | 24s · 16.51¢<br><sub>agent 18 · tools 6</sub> | 20s · 13.02¢<br><sub>agent 11 · tools 9</sub> | 20s · 13.47¢<br><sub>agent 15 · tools 5</sub> |
| travel-search-04 | 53s · 9.88¢<br><sub>agent 24 · tools 29</sub> | 110s · 18.14¢<br><sub>agent 37 · tools 73</sub> | 39s · 8.86¢<br><sub>agent 21 · tools 18</sub> |
| travel-search-07 | 228s · 36.60¢<br><sub>agent 58 · tools 170</sub> | 133s · 18.62¢<br><sub>agent 27 · tools 106</sub> | 82s · 30.72¢<br><sub>agent 27 · tools 55</sub> |
| web-app-records-05 | 108s · 16.28¢<br><sub>agent 29 · tools 79</sub> | 125s · 20.33¢<br><sub>agent 29 · tools 96</sub> | 90s · 18.27¢<br><sub>agent 26 · tools 64</sub> |
| web-app-records-06 | 49s · 13.90¢<br><sub>agent 16 · tools 33</sub> | 41s · 15.07¢<br><sub>agent 14 · tools 27</sub> | 38s · 14.35¢<br><sub>agent 13 · tools 25</sub> |

### Opus 5.6

| Task | Run 1 | Run 2 | Run 3 |
| --- | --: | --: | --: |
| account-chores-02 | 89s · 21.11¢<br><sub>agent 24 · tools 65</sub> | 85s · 14.99¢<br><sub>agent 21 · tools 64</sub> | 91s · 20.33¢<br><sub>agent 25 · tools 66</sub> |
| account-chores-04 | 64s · 21.03¢<br><sub>agent 23 · tools 41</sub> | 57s · 17.72¢<br><sub>agent 18 · tools 39</sub> | 58s · 17.89¢<br><sub>agent 18 · tools 40</sub> |
| app-qa-01 | 9s · 13.12¢<br><sub>agent 8 · tools 1</sub> | 10s · 5.99¢<br><sub>agent 8 · tools 2</sub> | 11s · 5.53¢<br><sub>agent 9 · tools 2</sub> |
| calendar-02 | 38s · 21.19¢<br><sub>agent 20 · tools 18</sub> | 50s · 22.77¢<br><sub>agent 21 · tools 29</sub> | 51s · 22.82¢<br><sub>agent 23 · tools 28</sub> |
| catalog-to-draft-05 | 109s · 30.94¢<br><sub>agent 29 · tools 80</sub> | 109s · 32.83¢<br><sub>agent 29 · tools 80</sub> | 106s · 33.73¢<br><sub>agent 27 · tools 79</sub> |
| collect-rows-03 | 40s · 18.04¢<br><sub>agent 22 · tools 18</sub> | 39s · 13.95¢<br><sub>agent 27 · tools 12</sub> | 33s · 12.48¢<br><sub>agent 24 · tools 9</sub> |
| coursework-03 | 34s · 24.73¢<br><sub>agent 14 · tools 20</sub> | 31s · 17.44¢<br><sub>agent 13 · tools 18</sub> | 40s · 17.18¢<br><sub>agent 17 · tools 23</sub> |
| coursework-07 | 21s · 13.89¢<br><sub>agent 15 · tools 6</sub> | 34s · 22.85¢<br><sub>agent 19 · tools 15</sub> | 33s · 22.30¢<br><sub>agent 19 · tools 14</sub> |
| dashboards-02 | 32s · 21.93¢<br><sub>agent 11 · tools 21</sub> | 29s · 21.28¢<br><sub>agent 12 · tools 17</sub> | 27s · 21.24¢<br><sub>agent 12 · tools 15</sub> |
| docs-sheets-05 | 18s · 9.59¢<br><sub>agent 9 · tools 9</sub> | 18s · 6.63¢<br><sub>agent 10 · tools 8</sub> | 18s · 9.83¢<br><sub>agent 9 · tools 9</sub> |
| docs-sheets-06 | 71s · 38.41¢<br><sub>agent 36 · tools 35</sub> | 104s · 36.77¢<br><sub>agent 41 · tools 63</sub> | 68s · 41.42¢<br><sub>agent 35 · tools 33</sub> |
| email-03 | 85s · 29.50¢<br><sub>agent 34 · tools 51</sub> | 78s · 29.96¢<br><sub>agent 30 · tools 48</sub> | 87s · 32.84¢<br><sub>agent 35 · tools 52</sub> |
| email-08 | 63s · 18.67¢<br><sub>agent 20 · tools 43</sub> | 66s · 17.76¢<br><sub>agent 21 · tools 45</sub> | 68s · 18.07¢<br><sub>agent 21 · tools 47</sub> |
| grocery-cart-03 | 211s · 29.52¢<br><sub>agent 35 · tools 176</sub> | 435s · 31.76¢<br><sub>agent 37 · tools 398</sub> | 366s · 29.82¢<br><sub>agent 32 · tools 334</sub> |
| job-apply-04 | 36s · 17.45¢<br><sub>agent 19 · tools 17</sub> | 39s · 19.73¢<br><sub>agent 24 · tools 15</sub> | 39s · 19.75¢<br><sub>agent 24 · tools 15</sub> |
| job-apply-07 | 34s · 23.22¢<br><sub>agent 20 · tools 14</sub> | 36s · 26.72¢<br><sub>agent 21 · tools 15</sub> | 34s · 26.63¢<br><sub>agent 21 · tools 13</sub> |
| job-apply-08 | 57s · 55.49¢<br><sub>agent 31 · tools 26</sub> | 45s · 48.60¢<br><sub>agent 29 · tools 16</sub> | 53s · 49.71¢<br><sub>agent 28 · tools 25</sub> |
| job-search-06 | 18s · 18.83¢<br><sub>agent 12 · tools 6</sub> | 17s · 19.00¢<br><sub>agent 11 · tools 6</sub> | 17s · 18.59¢<br><sub>agent 11 · tools 6</sub> |
| job-search-12 | 46s · 29.24¢<br><sub>agent 30 · tools 16</sub> | 52s · 34.65¢<br><sub>agent 29 · tools 23</sub> | 38s · 20.63¢<br><sub>agent 26 · tools 12</sub> |
| job-search-13 | 91s · 39.29¢<br><sub>agent 29 · tools 62</sub> | 93s · 58.61¢<br><sub>agent 33 · tools 60</sub> | 98s · 74.57¢<br><sub>agent 34 · tools 64</sub> |
| lead-research-01 | 16s · 13.16¢<br><sub>agent 14 · tools 2</sub> | 16s · 11.46¢<br><sub>agent 14 · tools 2</sub> | 16s · 13.54¢<br><sub>agent 14 · tools 2</sub> |
| lead-research-09 | 47s · 17.74¢<br><sub>agent 16 · tools 31</sub> | 54s · 20.57¢<br><sub>agent 19 · tools 35</sub> | 51s · 18.09¢<br><sub>agent 20 · tools 31</sub> |
| listings-filter-07 | 55s · 27.30¢<br><sub>agent 24 · tools 31</sub> | 68s · 27.98¢<br><sub>agent 23 · tools 45</sub> | 50s · 26.05¢<br><sub>agent 22 · tools 28</sub> |
| long-forms-01 | 12s · 9.07¢<br><sub>agent 10 · tools 2</sub> | 13s · 9.15¢<br><sub>agent 11 · tools 2</sub> | 14s · 9.63¢<br><sub>agent 13 · tools 1</sub> |
| maps-places-01 | 226s · 51.78¢<br><sub>agent 58 · tools 168</sub> | 153s · 39.98¢<br><sub>agent 39 · tools 114</sub> | 171s · 43.40¢<br><sub>agent 36 · tools 135</sub> |
| maps-places-02 | 33s · 30.01¢<br><sub>agent 14 · tools 19</sub> | 42s · 23.62¢<br><sub>agent 19 · tools 23</sub> | 37s · 30.08¢<br><sub>agent 19 · tools 18</sub> |
| price-compare-03 | 123s · 56.70¢<br><sub>agent 32 · tools 91</sub> | 158s · 61.41¢<br><sub>agent 42 · tools 116</sub> | 105s · 53.29¢<br><sub>agent 39 · tools 66</sub> |
| price-compare-07 | 136s · 61.67¢<br><sub>agent 42 · tools 94</sub> | 150s · 88.79¢<br><sub>agent 52 · tools 98</sub> | 120s · 69.19¢<br><sub>agent 33 · tools 87</sub> |
| research-lookup-01 | 53s · 14.76¢<br><sub>agent 15 · tools 38</sub> | 73s · 29.44¢<br><sub>agent 17 · tools 56</sub> | 44s · 13.19¢<br><sub>agent 18 · tools 26</sub> |
| research-lookup-07 | 11s · 9.85¢<br><sub>agent 8 · tools 3</sub> | 12s · 11.55¢<br><sub>agent 9 · tools 3</sub> | 11s · 9.60¢<br><sub>agent 8 · tools 3</sub> |
| research-lookup-12 | 14s · 14.16¢<br><sub>agent 10 · tools 4</sub> | 18s · 14.17¢<br><sub>agent 12 · tools 6</sub> | 15s · 12.07¢<br><sub>agent 8 · tools 7</sub> |
| shop-filter-04 | 126s · 40.76¢<br><sub>agent 53 · tools 73</sub> | 98s · 38.52¢<br><sub>agent 37 · tools 61</sub> | 212s · 52.51¢<br><sub>agent 49 · tools 163</sub> |
| shop-filter-07 | 142s · 39.21¢<br><sub>agent 32 · tools 110</sub> | 104s · 49.58¢<br><sub>agent 37 · tools 67</sub> | 126s · 55.89¢<br><sub>agent 54 · tools 72</sub> |
| social-read-draft-04 | 51s · 15.32¢<br><sub>agent 17 · tools 34</sub> | 67s · 24.04¢<br><sub>agent 23 · tools 44</sub> | 98s · 29.75¢<br><sub>agent 24 · tools 74</sub> |
| social-read-draft-05 | 44s · 28.92¢<br><sub>agent 17 · tools 27</sub> | 58s · 31.67¢<br><sub>agent 23 · tools 35</sub> | 21s · 23.76¢<br><sub>agent 16 · tools 5</sub> |
| summarize-media-04 | 50s · 26.75¢<br><sub>agent 29 · tools 21</sub> | 30s · 21.69¢<br><sub>agent 16 · tools 14</sub> | 25s · 19.26¢<br><sub>agent 13 · tools 12</sub> |
| travel-search-04 | 56s · 15.36¢<br><sub>agent 19 · tools 37</sub> | 34s · 15.92¢<br><sub>agent 14 · tools 20</sub> | 30s · 17.51¢<br><sub>agent 17 · tools 13</sub> |
| travel-search-07 | 133s · 49.10¢<br><sub>agent 32 · tools 101</sub> | 125s · 55.62¢<br><sub>agent 41 · tools 84</sub> | 130s · 40.80¢<br><sub>agent 32 · tools 98</sub> |
| web-app-records-05 | 100s · 46.50¢<br><sub>agent 24 · tools 76</sub> | 88s · 41.00¢<br><sub>agent 27 · tools 61</sub> | 88s · 52.12¢<br><sub>agent 29 · tools 59</sub> |
| web-app-records-06 | 55s · 23.00¢<br><sub>agent 21 · tools 34</sub> | 55s · 16.75¢<br><sub>agent 20 · tools 35</sub> | 53s · 24.32¢<br><sub>agent 20 · tools 33</sub> |
