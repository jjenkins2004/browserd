# browserd eadf78e, benchmark V6, 2026-12-31

40 web tasks ([what each one asks](../../suites/everyday/)), 3 runs of each on Haiku 5.5, Sonnet 5.6, Opus 5.6: 360 runs.
[results.json](results.json) has every run step by step.

| Model | When | Benchmark's commit | Passed | Spent |
| --- | --- | --- | --: | --: |
| Haiku 5.5 | 06:27 to 07:22 | `f1c24c6` | 105 of 120 | $1.60 |
| Sonnet 5.6 | 00:56 to 01:28, 13:18 to 13:33 | `1a0357d`, `f1c24c6` | 119 of 120 | $18.15 |
| Opus 5.6 | 14:48 to 15:14 | `1efe817` | 120 of 120 | $34.28 |

Spent is at list prices. The times are Pacific Standard Time.

- **What it is:** browserd as `main` had it on 2026-12-31: the fix to how it waits for a page to settle after a step,
  16 kinds of step in place of 22, and its code cleaned up
- **Machine:** a PC with Windows 11 Home, AMD Ryzen 7 5800XT, 48 GB. Claude Code 2.1.358, Chrome 159.0.8154.113
- **How it ran:** 33 tasks ran on a saved copy of their sites and 7 in the real apps of a test account. Runs set aside
  and done again: 0. On Haiku and Sonnet three of the saved ones ran at once, and the real ones after them. On Opus
  four ran at once, with the real ones beside them. How long the models think was left at Claude Code's default

## What went wrong

- **The Sonnet batch stopped at 01:28 with 19 runs to go,** all in the real apps: a fault of the benchmark had signed
  the test account out. They ran from 13:18, with the fault mended.
- **Not in here:** 89 runs on Opus from earlier that day. They were stopped so that the benchmark could be made
  faster, and all of Opus was run anew.

A task has 3 to 11 lines, the things that must be right at its end, and a run passes when it meets them all.
These runs did not:

| Model | Run | Lines met |
| --- | --- | --: |
| Haiku 5.5 | account-chores-02-r2 | 5 of 6 |
| Haiku 5.5 | account-chores-04-r2 | 4 of 5 |
| Haiku 5.5 | account-chores-04-r3 | 4 of 5 |
| Haiku 5.5 | email-03-r1 | 6 of 7 |
| Haiku 5.5 | email-08-r1 | 6 of 7 |
| Haiku 5.5 | email-08-r2 | 6 of 7 |
| Haiku 5.5 | email-08-r3 | 6 of 7 |
| Haiku 5.5 | lead-research-01-r2 | 3 of 4 |
| Haiku 5.5 | maps-places-01-r1 | 7 of 8 |
| Haiku 5.5 | price-compare-07-r1 | 6 of 7 |
| Haiku 5.5 | price-compare-07-r3 | 6 of 7 |
| Haiku 5.5 | research-lookup-01-r2 | 6 of 8 |
| Haiku 5.5 | research-lookup-01-r3 | 7 of 8 |
| Haiku 5.5 | travel-search-07-r1 | 3 of 5 |
| Haiku 5.5 | travel-search-07-r2 | 3 of 5 |
| Sonnet 5.6 | catalog-to-draft-05-r3 | 7 of 8 |

## Each run

Its seconds and its cost in cents, with ✗ if it failed. Under them, where the seconds went: to the agent, which thinks
and writes, and to its tool calls, while it waited for their answers.

### Haiku 5.5

| Task | Run 1 | Run 2 | Run 3 |
| --- | --: | --: | --: |
| account-chores-02 | 25s · 0.52¢<br><sub>agent 12 · tools 13</sub> | **✗ 42s · 0.89¢**<br><sub>agent 31 · tools 11</sub> | 26s · 0.38¢<br><sub>agent 13 · tools 13</sub> |
| account-chores-04 | 39s · 0.72¢<br><sub>agent 26 · tools 13</sub> | **✗ 41s · 0.72¢**<br><sub>agent 25 · tools 16</sub> | **✗ 29s · 0.49¢**<br><sub>agent 17 · tools 12</sub> |
| app-qa-01 | 27s · 0.84¢<br><sub>agent 22 · tools 5</sub> | 23s · 0.52¢<br><sub>agent 18 · tools 5</sub> | 18s · 0.48¢<br><sub>agent 13 · tools 5</sub> |
| calendar-02 | 22s · 0.53¢<br><sub>agent 16 · tools 6</sub> | 23s · 0.64¢<br><sub>agent 17 · tools 6</sub> | 43s · 0.73¢<br><sub>agent 21 · tools 22</sub> |
| catalog-to-draft-05 | 92s · 1.79¢<br><sub>agent 56 · tools 36</sub> | 70s · 1.02¢<br><sub>agent 29 · tools 41</sub> | 87s · 1.70¢<br><sub>agent 44 · tools 43</sub> |
| collect-rows-03 | 33s · 0.92¢<br><sub>agent 27 · tools 6</sub> | 42s · 0.73¢<br><sub>agent 26 · tools 16</sub> | 33s · 0.65¢<br><sub>agent 25 · tools 8</sub> |
| coursework-03 | 20s · 0.67¢<br><sub>agent 11 · tools 9</sub> | 17s · 0.52¢<br><sub>agent 8 · tools 9</sub> | 21s · 0.79¢<br><sub>agent 13 · tools 8</sub> |
| coursework-07 | 22s · 0.66¢<br><sub>agent 13 · tools 9</sub> | 22s · 0.69¢<br><sub>agent 14 · tools 8</sub> | 22s · 0.63¢<br><sub>agent 13 · tools 9</sub> |
| dashboards-02 | 38s · 0.31¢<br><sub>agent 29 · tools 9</sub> | 31s · 0.40¢<br><sub>agent 17 · tools 14</sub> | 24s · 0.30¢<br><sub>agent 13 · tools 11</sub> |
| docs-sheets-05 | 22s · 0.54¢<br><sub>agent 19 · tools 3</sub> | 21s · 0.52¢<br><sub>agent 18 · tools 3</sub> | 16s · 0.44¢<br><sub>agent 12 · tools 4</sub> |
| docs-sheets-06 | 47s · 0.93¢<br><sub>agent 28 · tools 19</sub> | 41s · 0.71¢<br><sub>agent 22 · tools 19</sub> | 44s · 0.90¢<br><sub>agent 25 · tools 19</sub> |
| email-03 | **✗ 37s · 1.12¢**<br><sub>agent 30 · tools 7</sub> | 38s · 1.06¢<br><sub>agent 26 · tools 12</sub> | 40s · 1.16¢<br><sub>agent 30 · tools 10</sub> |
| email-08 | **✗ 52s · 0.70¢**<br><sub>agent 23 · tools 29</sub> | **✗ 42s · 0.83¢**<br><sub>agent 28 · tools 14</sub> | **✗ 37s · 0.71¢**<br><sub>agent 24 · tools 13</sub> |
| grocery-cart-03 | 106s · 1.24¢<br><sub>agent 34 · tools 72</sub> | 102s · 1.47¢<br><sub>agent 38 · tools 64</sub> | 134s · 1.46¢<br><sub>agent 42 · tools 92</sub> |
| job-apply-04 | 23s · 0.85¢<br><sub>agent 15 · tools 8</sub> | 22s · 0.80¢<br><sub>agent 14 · tools 8</sub> | 26s · 0.84¢<br><sub>agent 15 · tools 11</sub> |
| job-apply-07 | 27s · 0.71¢<br><sub>agent 15 · tools 12</sub> | 43s · 1.23¢<br><sub>agent 30 · tools 13</sub> | 32s · 0.86¢<br><sub>agent 20 · tools 12</sub> |
| job-apply-08 | 25s · 0.90¢<br><sub>agent 16 · tools 9</sub> | 39s · 1.27¢<br><sub>agent 25 · tools 14</sub> | 36s · 1.17¢<br><sub>agent 26 · tools 10</sub> |
| job-search-06 | 23s · 0.60¢<br><sub>agent 14 · tools 9</sub> | 16s · 0.42¢<br><sub>agent 9 · tools 7</sub> | 23s · 0.72¢<br><sub>agent 15 · tools 8</sub> |
| job-search-12 | 69s · 1.26¢<br><sub>agent 35 · tools 34</sub> | 71s · 1.50¢<br><sub>agent 40 · tools 31</sub> | 68s · 1.59¢<br><sub>agent 47 · tools 21</sub> |
| job-search-13 | 134s · 3.31¢<br><sub>agent 82 · tools 52</sub> | 103s · 2.77¢<br><sub>agent 69 · tools 34</sub> | 172s · 4.77¢<br><sub>agent 104 · tools 68</sub> |
| lead-research-01 | 19s · 0.52¢<br><sub>agent 15 · tools 4</sub> | **✗ 22s · 0.70¢**<br><sub>agent 18 · tools 4</sub> | 42s · 1.19¢<br><sub>agent 32 · tools 10</sub> |
| lead-research-09 | 31s · 0.65¢<br><sub>agent 15 · tools 16</sub> | 45s · 1.16¢<br><sub>agent 26 · tools 19</sub> | 32s · 0.65¢<br><sub>agent 16 · tools 16</sub> |
| listings-filter-07 | 69s · 2.05¢<br><sub>agent 38 · tools 31</sub> | 85s · 1.68¢<br><sub>agent 46 · tools 39</sub> | 90s · 2.99¢<br><sub>agent 53 · tools 37</sub> |
| long-forms-01 | 23s · 0.55¢<br><sub>agent 15 · tools 8</sub> | 21s · 0.51¢<br><sub>agent 14 · tools 7</sub> | 24s · 0.57¢<br><sub>agent 17 · tools 7</sub> |
| maps-places-01 | **✗ 60s · 0.79¢**<br><sub>agent 25 · tools 35</sub> | 62s · 0.82¢<br><sub>agent 28 · tools 34</sub> | 75s · 1.14¢<br><sub>agent 32 · tools 43</sub> |
| maps-places-02 | 41s · 0.76¢<br><sub>agent 24 · tools 17</sub> | 59s · 1.17¢<br><sub>agent 39 · tools 20</sub> | 30s · 0.62¢<br><sub>agent 19 · tools 11</sub> |
| price-compare-03 | 119s · 2.68¢<br><sub>agent 64 · tools 55</sub> | 231s · 10.04¢<br><sub>agent 159 · tools 72</sub> | 230s · 7.66¢<br><sub>agent 145 · tools 85</sub> |
| price-compare-07 | **✗ 122s · 4.03¢**<br><sub>agent 65 · tools 57</sub> | 116s · 4.51¢<br><sub>agent 71 · tools 45</sub> | **✗ 118s · 4.48¢**<br><sub>agent 71 · tools 47</sub> |
| research-lookup-01 | 52s · 1.19¢<br><sub>agent 34 · tools 18</sub> | **✗ 31s · 0.53¢**<br><sub>agent 19 · tools 12</sub> | **✗ 40s · 0.93¢**<br><sub>agent 25 · tools 15</sub> |
| research-lookup-07 | 22s · 0.43¢<br><sub>agent 12 · tools 10</sub> | 21s · 0.29¢<br><sub>agent 10 · tools 11</sub> | 18s · 0.31¢<br><sub>agent 9 · tools 9</sub> |
| research-lookup-12 | 16s · 0.46¢<br><sub>agent 8 · tools 8</sub> | 13s · 0.49¢<br><sub>agent 9 · tools 4</sub> | 15s · 0.63¢<br><sub>agent 11 · tools 4</sub> |
| shop-filter-04 | 57s · 2.62¢<br><sub>agent 36 · tools 21</sub> | 55s · 2.00¢<br><sub>agent 34 · tools 21</sub> | 43s · 1.81¢<br><sub>agent 24 · tools 19</sub> |
| shop-filter-07 | 92s · 2.44¢<br><sub>agent 49 · tools 43</sub> | 104s · 2.85¢<br><sub>agent 62 · tools 42</sub> | 105s · 3.24¢<br><sub>agent 62 · tools 43</sub> |
| social-read-draft-04 | 26s · 0.62¢<br><sub>agent 12 · tools 14</sub> | 22s · 0.23¢<br><sub>agent 9 · tools 13</sub> | 23s · 0.49¢<br><sub>agent 11 · tools 12</sub> |
| social-read-draft-05 | 30s · 0.71¢<br><sub>agent 23 · tools 7</sub> | 38s · 0.61¢<br><sub>agent 18 · tools 20</sub> | 140s · 0.69¢<br><sub>agent 23 · tools 117</sub> |
| summarize-media-04 | 34s · 1.00¢<br><sub>agent 22 · tools 12</sub> | 32s · 0.91¢<br><sub>agent 16 · tools 16</sub> | 27s · 0.75¢<br><sub>agent 16 · tools 11</sub> |
| travel-search-04 | 27s · 0.43¢<br><sub>agent 11 · tools 16</sub> | 29s · 0.56¢<br><sub>agent 11 · tools 18</sub> | 26s · 0.43¢<br><sub>agent 11 · tools 15</sub> |
| travel-search-07 | **✗ 107s · 2.66¢**<br><sub>agent 75 · tools 32</sub> | **✗ 142s · 4.20¢**<br><sub>agent 102 · tools 40</sub> | 73s · 1.73¢<br><sub>agent 47 · tools 26</sub> |
| web-app-records-05 | 128s · 2.74¢<br><sub>agent 71 · tools 57</sub> | 214s · 4.42¢<br><sub>agent 123 · tools 91</sub> | 130s · 3.21¢<br><sub>agent 81 · tools 49</sub> |
| web-app-records-06 | 45s · 0.95¢<br><sub>agent 25 · tools 20</sub> | 67s · 1.36¢<br><sub>agent 39 · tools 28</sub> | 46s · 0.94¢<br><sub>agent 27 · tools 19</sub> |

### Sonnet 5.6

| Task | Run 1 | Run 2 | Run 3 |
| --- | --: | --: | --: |
| account-chores-02 | 29s · 12.54¢<br><sub>agent 20 · tools 9</sub> | 30s · 8.45¢<br><sub>agent 20 · tools 10</sub> | 34s · 9.30¢<br><sub>agent 23 · tools 11</sub> |
| account-chores-04 | 26s · 8.34¢<br><sub>agent 17 · tools 9</sub> | 25s · 7.45¢<br><sub>agent 14 · tools 11</sub> | 20s · 6.07¢<br><sub>agent 12 · tools 8</sub> |
| app-qa-01 | 24s · 12.67¢<br><sub>agent 19 · tools 5</sub> | 20s · 7.06¢<br><sub>agent 16 · tools 4</sub> | 22s · 7.72¢<br><sub>agent 17 · tools 5</sub> |
| calendar-02 | 25s · 9.95¢<br><sub>agent 17 · tools 8</sub> | 34s · 15.94¢<br><sub>agent 21 · tools 13</sub> | 24s · 8.68¢<br><sub>agent 15 · tools 9</sub> |
| catalog-to-draft-05 | 84s · 43.48¢<br><sub>agent 47 · tools 37</sub> | 58s · 27.64¢<br><sub>agent 29 · tools 29</sub> | **✗ 55s · 14.35¢**<br><sub>agent 26 · tools 29</sub> |
| collect-rows-03 | 33s · 13.38¢<br><sub>agent 28 · tools 5</sub> | 29s · 8.72¢<br><sub>agent 25 · tools 4</sub> | 30s · 9.66¢<br><sub>agent 25 · tools 5</sub> |
| coursework-03 | 17s · 10.74¢<br><sub>agent 10 · tools 7</sub> | 20s · 12.16¢<br><sub>agent 12 · tools 8</sub> | 17s · 9.87¢<br><sub>agent 9 · tools 8</sub> |
| coursework-07 | 24s · 10.45¢<br><sub>agent 15 · tools 9</sub> | 26s · 10.25¢<br><sub>agent 18 · tools 8</sub> | 23s · 9.91¢<br><sub>agent 15 · tools 8</sub> |
| dashboards-02 | 22s · 5.33¢<br><sub>agent 9 · tools 13</sub> | 22s · 5.42¢<br><sub>agent 9 · tools 13</sub> | 20s · 7.80¢<br><sub>agent 9 · tools 11</sub> |
| docs-sheets-05 | 10s · 4.71¢<br><sub>agent 8 · tools 2</sub> | 12s · 4.62¢<br><sub>agent 9 · tools 3</sub> | 10s · 4.22¢<br><sub>agent 8 · tools 2</sub> |
| docs-sheets-06 | 42s · 15.19¢<br><sub>agent 20 · tools 22</sub> | 49s · 12.39¢<br><sub>agent 21 · tools 28</sub> | 39s · 12.73¢<br><sub>agent 20 · tools 19</sub> |
| email-03 | 38s · 12.30¢<br><sub>agent 23 · tools 15</sub> | 35s · 12.15¢<br><sub>agent 24 · tools 11</sub> | 34s · 12.42¢<br><sub>agent 24 · tools 10</sub> |
| email-08 | 29s · 10.64¢<br><sub>agent 20 · tools 9</sub> | 31s · 9.23¢<br><sub>agent 20 · tools 11</sub> | 29s · 10.68¢<br><sub>agent 21 · tools 8</sub> |
| grocery-cart-03 | 91s · 23.79¢<br><sub>agent 32 · tools 59</sub> | 88s · 18.18¢<br><sub>agent 26 · tools 62</sub> | 85s · 16.75¢<br><sub>agent 29 · tools 56</sub> |
| job-apply-04 | 31s · 10.96¢<br><sub>agent 22 · tools 9</sub> | 28s · 10.91¢<br><sub>agent 19 · tools 9</sub> | 26s · 13.95¢<br><sub>agent 17 · tools 9</sub> |
| job-apply-07 | 43s · 14.29¢<br><sub>agent 27 · tools 16</sub> | 38s · 12.49¢<br><sub>agent 22 · tools 16</sub> | 38s · 11.98¢<br><sub>agent 23 · tools 15</sub> |
| job-apply-08 | 35s · 15.70¢<br><sub>agent 25 · tools 10</sub> | 32s · 13.54¢<br><sub>agent 23 · tools 9</sub> | 35s · 12.22¢<br><sub>agent 21 · tools 14</sub> |
| job-search-06 | 20s · 9.10¢<br><sub>agent 12 · tools 8</sub> | 20s · 11.39¢<br><sub>agent 12 · tools 8</sub> | 18s · 10.92¢<br><sub>agent 10 · tools 8</sub> |
| job-search-12 | 51s · 15.39¢<br><sub>agent 29 · tools 22</sub> | 49s · 16.35¢<br><sub>agent 29 · tools 20</sub> | 43s · 14.66¢<br><sub>agent 28 · tools 15</sub> |
| job-search-13 | 68s · 24.69¢<br><sub>agent 35 · tools 33</sub> | 66s · 20.27¢<br><sub>agent 33 · tools 33</sub> | 64s · 25.26¢<br><sub>agent 36 · tools 28</sub> |
| lead-research-01 | 15s · 7.55¢<br><sub>agent 11 · tools 4</sub> | 18s · 6.94¢<br><sub>agent 14 · tools 4</sub> | 16s · 7.12¢<br><sub>agent 12 · tools 4</sub> |
| lead-research-09 | 46s · 12.74¢<br><sub>agent 24 · tools 22</sub> | 40s · 16.17¢<br><sub>agent 22 · tools 18</sub> | 41s · 16.56¢<br><sub>agent 23 · tools 18</sub> |
| listings-filter-07 | 55s · 20.66¢<br><sub>agent 28 · tools 27</sub> | 47s · 22.78¢<br><sub>agent 22 · tools 25</sub> | 54s · 20.99¢<br><sub>agent 28 · tools 26</sub> |
| long-forms-01 | 20s · 5.97¢<br><sub>agent 13 · tools 7</sub> | 21s · 6.62¢<br><sub>agent 13 · tools 8</sub> | 20s · 5.91¢<br><sub>agent 13 · tools 7</sub> |
| maps-places-01 | 231s · 24.23¢<br><sub>agent 44 · tools 187</sub> | 115s · 16.28¢<br><sub>agent 33 · tools 82</sub> | 229s · 40.38¢<br><sub>agent 76 · tools 153</sub> |
| maps-places-02 | 46s · 19.29¢<br><sub>agent 25 · tools 21</sub> | 32s · 16.15¢<br><sub>agent 20 · tools 12</sub> | 32s · 15.43¢<br><sub>agent 19 · tools 13</sub> |
| price-compare-03 | 104s · 30.70¢<br><sub>agent 48 · tools 56</sub> | 86s · 25.49¢<br><sub>agent 46 · tools 40</sub> | 84s · 31.09¢<br><sub>agent 46 · tools 38</sub> |
| price-compare-07 | 93s · 40.52¢<br><sub>agent 42 · tools 51</sub> | 101s · 45.51¢<br><sub>agent 43 · tools 58</sub> | 88s · 47.44¢<br><sub>agent 38 · tools 50</sub> |
| research-lookup-01 | 53s · 19.60¢<br><sub>agent 30 · tools 23</sub> | 37s · 12.87¢<br><sub>agent 20 · tools 17</sub> | 61s · 23.51¢<br><sub>agent 31 · tools 30</sub> |
| research-lookup-07 | 14s · 5.59¢<br><sub>agent 9 · tools 5</sub> | 14s · 4.79¢<br><sub>agent 8 · tools 6</sub> | 11s · 7.60¢<br><sub>agent 6 · tools 5</sub> |
| research-lookup-12 | 14s · 9.24¢<br><sub>agent 10 · tools 4</sub> | 13s · 8.78¢<br><sub>agent 9 · tools 4</sub> | 13s · 8.87¢<br><sub>agent 9 · tools 4</sub> |
| shop-filter-04 | 57s · 25.45¢<br><sub>agent 29 · tools 28</sub> | 68s · 35.48¢<br><sub>agent 39 · tools 29</sub> | 75s · 35.26¢<br><sub>agent 40 · tools 35</sub> |
| shop-filter-07 | 66s · 28.77¢<br><sub>agent 33 · tools 33</sub> | 82s · 27.15¢<br><sub>agent 39 · tools 43</sub> | 79s · 23.98¢<br><sub>agent 33 · tools 46</sub> |
| social-read-draft-04 | 46s · 6.97¢<br><sub>agent 19 · tools 27</sub> | 40s · 5.86¢<br><sub>agent 18 · tools 22</sub> | 37s · 8.05¢<br><sub>agent 19 · tools 18</sub> |
| social-read-draft-05 | 23s · 9.74¢<br><sub>agent 18 · tools 5</sub> | 32s · 10.56¢<br><sub>agent 22 · tools 10</sub> | 26s · 8.35¢<br><sub>agent 18 · tools 8</sub> |
| summarize-media-04 | 29s · 12.24¢<br><sub>agent 16 · tools 13</sub> | 25s · 10.33¢<br><sub>agent 14 · tools 11</sub> | 32s · 14.08¢<br><sub>agent 25 · tools 7</sub> |
| travel-search-04 | 61s · 14.70¢<br><sub>agent 34 · tools 27</sub> | 23s · 3.42¢<br><sub>agent 12 · tools 11</sub> | 27s · 5.61¢<br><sub>agent 16 · tools 11</sub> |
| travel-search-07 | 73s · 21.96¢<br><sub>agent 41 · tools 32</sub> | 56s · 17.23¢<br><sub>agent 31 · tools 25</sub> | 123s · 24.74¢<br><sub>agent 42 · tools 81</sub> |
| web-app-records-05 | 66s · 20.61¢<br><sub>agent 30 · tools 36</sub> | 67s · 23.57¢<br><sub>agent 26 · tools 41</sub> | 59s · 21.05¢<br><sub>agent 21 · tools 38</sub> |
| web-app-records-06 | 57s · 14.43¢<br><sub>agent 18 · tools 39</sub> | 53s · 11.50¢<br><sub>agent 15 · tools 38</sub> | 33s · 12.65¢<br><sub>agent 15 · tools 18</sub> |

### Opus 5.6

| Task | Run 1 | Run 2 | Run 3 |
| --- | --: | --: | --: |
| account-chores-02 | 26s · 13.88¢<br><sub>agent 16 · tools 10</sub> | 29s · 13.01¢<br><sub>agent 17 · tools 12</sub> | 25s · 11.23¢<br><sub>agent 15 · tools 10</sub> |
| account-chores-04 | 25s · 14.29¢<br><sub>agent 15 · tools 10</sub> | 30s · 15.26¢<br><sub>agent 21 · tools 9</sub> | 23s · 10.95¢<br><sub>agent 12 · tools 11</sub> |
| app-qa-01 | 23s · 20.19¢<br><sub>agent 13 · tools 10</sub> | 24s · 13.78¢<br><sub>agent 14 · tools 10</sub> | 26s · 13.70¢<br><sub>agent 15 · tools 11</sub> |
| calendar-02 | 29s · 14.42¢<br><sub>agent 15 · tools 14</sub> | 33s · 14.25¢<br><sub>agent 19 · tools 14</sub> | 20s · 12.31¢<br><sub>agent 14 · tools 6</sub> |
| catalog-to-draft-05 | 68s · 33.36¢<br><sub>agent 35 · tools 33</sub> | 70s · 33.07¢<br><sub>agent 31 · tools 39</sub> | 69s · 37.52¢<br><sub>agent 33 · tools 36</sub> |
| collect-rows-03 | 38s · 18.05¢<br><sub>agent 33 · tools 5</sub> | 36s · 15.52¢<br><sub>agent 29 · tools 7</sub> | 37s · 16.79¢<br><sub>agent 32 · tools 5</sub> |
| coursework-03 | 43s · 27.69¢<br><sub>agent 19 · tools 24</sub> | 34s · 24.50¢<br><sub>agent 17 · tools 17</sub> | 23s · 21.84¢<br><sub>agent 14 · tools 9</sub> |
| coursework-07 | 24s · 23.21¢<br><sub>agent 16 · tools 8</sub> | 35s · 30.29¢<br><sub>agent 21 · tools 14</sub> | 22s · 20.95¢<br><sub>agent 14 · tools 8</sub> |
| dashboards-02 | 23s · 15.02¢<br><sub>agent 11 · tools 12</sub> | 27s · 15.32¢<br><sub>agent 12 · tools 15</sub> | 21s · 10.16¢<br><sub>agent 11 · tools 10</sub> |
| docs-sheets-05 | 12s · 8.92¢<br><sub>agent 8 · tools 4</sub> | 13s · 7.99¢<br><sub>agent 9 · tools 4</sub> | 10s · 8.28¢<br><sub>agent 8 · tools 2</sub> |
| docs-sheets-06 | 38s · 26.86¢<br><sub>agent 22 · tools 16</sub> | 39s · 24.03¢<br><sub>agent 21 · tools 18</sub> | 39s · 26.77¢<br><sub>agent 23 · tools 16</sub> |
| email-03 | 49s · 42.02¢<br><sub>agent 31 · tools 18</sub> | 32s · 25.91¢<br><sub>agent 23 · tools 9</sub> | 35s · 27.30¢<br><sub>agent 21 · tools 14</sub> |
| email-08 | 40s · 21.82¢<br><sub>agent 25 · tools 15</sub> | 38s · 21.44¢<br><sub>agent 26 · tools 12</sub> | 37s · 20.33¢<br><sub>agent 24 · tools 13</sub> |
| grocery-cart-03 | 114s · 53.50¢<br><sub>agent 41 · tools 73</sub> | 98s · 42.91¢<br><sub>agent 40 · tools 58</sub> | 92s · 49.90¢<br><sub>agent 35 · tools 57</sub> |
| job-apply-04 | 31s · 21.06¢<br><sub>agent 21 · tools 10</sub> | 31s · 20.21¢<br><sub>agent 22 · tools 9</sub> | 27s · 23.17¢<br><sub>agent 18 · tools 9</sub> |
| job-apply-07 | 44s · 24.53¢<br><sub>agent 25 · tools 19</sub> | 42s · 24.57¢<br><sub>agent 25 · tools 17</sub> | 36s · 19.23¢<br><sub>agent 20 · tools 16</sub> |
| job-apply-08 | 48s · 42.25¢<br><sub>agent 37 · tools 11</sub> | 51s · 49.95¢<br><sub>agent 39 · tools 12</sub> | 34s · 23.92¢<br><sub>agent 26 · tools 8</sub> |
| job-search-06 | 26s · 15.69¢<br><sub>agent 17 · tools 9</sub> | 21s · 18.54¢<br><sub>agent 14 · tools 7</sub> | 22s · 19.18¢<br><sub>agent 14 · tools 8</sub> |
| job-search-12 | 53s · 31.08¢<br><sub>agent 32 · tools 21</sub> | 50s · 39.79¢<br><sub>agent 33 · tools 17</sub> | 47s · 30.03¢<br><sub>agent 32 · tools 15</sub> |
| job-search-13 | 77s · 52.58¢<br><sub>agent 38 · tools 39</sub> | 61s · 48.13¢<br><sub>agent 33 · tools 28</sub> | 84s · 54.90¢<br><sub>agent 38 · tools 46</sub> |
| lead-research-01 | 18s · 10.25¢<br><sub>agent 13 · tools 5</sub> | 20s · 14.00¢<br><sub>agent 16 · tools 4</sub> | 21s · 8.65¢<br><sub>agent 17 · tools 4</sub> |
| lead-research-09 | 44s · 20.45¢<br><sub>agent 20 · tools 24</sub> | 40s · 22.19¢<br><sub>agent 21 · tools 19</sub> | 30s · 26.02¢<br><sub>agent 17 · tools 13</sub> |
| listings-filter-07 | 102s · 52.82¢<br><sub>agent 30 · tools 72</sub> | 72s · 34.25¢<br><sub>agent 26 · tools 46</sub> | 72s · 31.87¢<br><sub>agent 24 · tools 48</sub> |
| long-forms-01 | 25s · 13.78¢<br><sub>agent 16 · tools 9</sub> | 25s · 14.06¢<br><sub>agent 16 · tools 9</sub> | 26s · 13.96¢<br><sub>agent 18 · tools 8</sub> |
| maps-places-01 | 130s · 40.00¢<br><sub>agent 42 · tools 88</sub> | 124s · 38.82¢<br><sub>agent 37 · tools 87</sub> | 230s · 32.72¢<br><sub>agent 40 · tools 190</sub> |
| maps-places-02 | 42s · 27.25¢<br><sub>agent 22 · tools 20</sub> | 38s · 22.37¢<br><sub>agent 22 · tools 16</sub> | 36s · 25.46¢<br><sub>agent 22 · tools 14</sub> |
| price-compare-03 | 95s · 64.92¢<br><sub>agent 39 · tools 56</sub> | 109s · 69.61¢<br><sub>agent 45 · tools 64</sub> | 100s · 70.42¢<br><sub>agent 39 · tools 61</sub> |
| price-compare-07 | 83s · 82.30¢<br><sub>agent 39 · tools 44</sub> | 85s · 77.17¢<br><sub>agent 44 · tools 41</sub> | 93s · 97.98¢<br><sub>agent 44 · tools 49</sub> |
| research-lookup-01 | 65s · 16.48¢<br><sub>agent 25 · tools 40</sub> | 59s · 15.97¢<br><sub>agent 27 · tools 32</sub> | 56s · 26.57¢<br><sub>agent 33 · tools 23</sub> |
| research-lookup-07 | 15s · 12.91¢<br><sub>agent 10 · tools 5</sub> | 15s · 14.07¢<br><sub>agent 9 · tools 6</sub> | 15s · 14.14¢<br><sub>agent 10 · tools 5</sub> |
| research-lookup-12 | 17s · 17.75¢<br><sub>agent 10 · tools 7</sub> | 17s · 13.23¢<br><sub>agent 10 · tools 7</sub> | 17s · 13.31¢<br><sub>agent 10 · tools 7</sub> |
| shop-filter-04 | 82s · 69.30¢<br><sub>agent 46 · tools 36</sub> | 85s · 53.27¢<br><sub>agent 44 · tools 41</sub> | 54s · 43.29¢<br><sub>agent 31 · tools 23</sub> |
| shop-filter-07 | 61s · 43.58¢<br><sub>agent 34 · tools 27</sub> | 127s · 71.15¢<br><sub>agent 65 · tools 62</sub> | 68s · 47.51¢<br><sub>agent 38 · tools 30</sub> |
| social-read-draft-04 | 44s · 15.99¢<br><sub>agent 22 · tools 22</sub> | 54s · 14.79¢<br><sub>agent 24 · tools 30</sub> | 44s · 14.64¢<br><sub>agent 21 · tools 23</sub> |
| social-read-draft-05 | 87s · 20.62¢<br><sub>agent 29 · tools 58</sub> | 28s · 24.84¢<br><sub>agent 18 · tools 10</sub> | 53s · 25.52¢<br><sub>agent 24 · tools 29</sub> |
| summarize-media-04 | 23s · 26.10¢<br><sub>agent 17 · tools 6</sub> | 23s · 19.04¢<br><sub>agent 16 · tools 7</sub> | 25s · 23.37¢<br><sub>agent 18 · tools 7</sub> |
| travel-search-04 | 35s · 13.86¢<br><sub>agent 16 · tools 19</sub> | 55s · 21.45¢<br><sub>agent 30 · tools 25</sub> | 34s · 14.16¢<br><sub>agent 14 · tools 20</sub> |
| travel-search-07 | 72s · 46.64¢<br><sub>agent 34 · tools 38</sub> | 64s · 41.86¢<br><sub>agent 32 · tools 32</sub> | 110s · 60.72¢<br><sub>agent 43 · tools 67</sub> |
| web-app-records-05 | 76s · 37.30¢<br><sub>agent 30 · tools 46</sub> | 76s · 35.97¢<br><sub>agent 28 · tools 48</sub> | 54s · 33.69¢<br><sub>agent 28 · tools 26</sub> |
| web-app-records-06 | 44s · 26.25¢<br><sub>agent 22 · tools 22</sub> | 39s · 25.27¢<br><sub>agent 20 · tools 19</sub> | 35s · 24.61¢<br><sub>agent 17 · tools 18</sub> |
