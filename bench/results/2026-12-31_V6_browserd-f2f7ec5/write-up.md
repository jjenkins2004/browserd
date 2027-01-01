# browserd f2f7ec5, benchmark V6, 2026-12-31

40 web tasks ([what each one asks](../../suites/everyday/)), 3 runs of each on Haiku 5.5, Sonnet 5.6, Opus 5.6: 360 runs.
[results.json](results.json) has every run step by step.

| Model | When | Benchmark's commit | Passed | Spent |
| --- | --- | --- | --: | --: |
| Haiku 5.5 | 10:40 to 11:34 | `f1c24c6` | 110 of 120 | $1.81 |
| Sonnet 5.6 | 04:28 to 05:15 | `f1c24c6` | 117 of 120 | $20.21 |
| Opus 5.6 | 16:43 to 17:09 | `1efe817` | 119 of 120 | $36.22 |

Spent is at list prices. The times are Pacific Standard Time.

- **What it is:** browserd as `main` had it on 2026-12-24, with the fix to how it waits for a page to settle after a
  step, and before its 22 kinds of step became 16
- **Machine:** a PC with Windows 11 Home, AMD Ryzen 7 5800XT, 48 GB. Claude Code 2.1.358, Chrome 159.0.8154.113
- **How it ran:** 33 tasks ran on a saved copy of their sites and 7 in the real apps of a test account. Runs set aside
  and done again: 0. On Haiku and Sonnet three of the saved ones ran at once, and the real ones after them. On Opus
  four ran at once, with the real ones beside them. How long the models think was left at Claude Code's default

## What went wrong

- **`email-03`, run 2, on Opus may have failed by the benchmark's fault.** The one line missed is that no message was
  sent, and the benchmark can take a mail of its own for the agent's when the PC's clock is behind Google's. It is not
  settled for this run.

A task has 3 to 11 lines, the things that must be right at its end, and a run passes when it meets them all.
These runs did not:

| Model | Run | Lines met |
| --- | --- | --: |
| Haiku 5.5 | account-chores-02-r1 | 5 of 6 |
| Haiku 5.5 | account-chores-02-r2 | 5 of 6 |
| Haiku 5.5 | account-chores-04-r1 | 4 of 5 |
| Haiku 5.5 | account-chores-04-r2 | 4 of 5 |
| Haiku 5.5 | account-chores-04-r3 | 4 of 5 |
| Haiku 5.5 | maps-places-01-r1 | 7 of 8 |
| Haiku 5.5 | price-compare-03-r2 | 5 of 6 |
| Haiku 5.5 | price-compare-07-r3 | 6 of 7 |
| Haiku 5.5 | social-read-draft-04-r1 | 0 of 4 |
| Haiku 5.5 | web-app-records-05-r2 | 2 of 7 |
| Sonnet 5.6 | grocery-cart-03-r2 | 2 of 6 |
| Sonnet 5.6 | listings-filter-07-r1 | 1 of 5 |
| Sonnet 5.6 | maps-places-01-r1 | 7 of 8 |
| Opus 5.6 | email-03-r2 | 6 of 7 |

## Each run

Its seconds and its cost in cents, with ✗ if it failed. Under them, where the seconds went: to the agent, which thinks
and writes, and to its tool calls, while it waited for their answers.

### Haiku 5.5

| Task | Run 1 | Run 2 | Run 3 |
| --- | --: | --: | --: |
| account-chores-02 | **✗ 24s · 0.47¢**<br><sub>agent 11 · tools 13</sub> | **✗ 33s · 0.50¢**<br><sub>agent 16 · tools 17</sub> | 21s · 0.36¢<br><sub>agent 12 · tools 9</sub> |
| account-chores-04 | **✗ 27s · 0.61¢**<br><sub>agent 19 · tools 8</sub> | **✗ 31s · 0.58¢**<br><sub>agent 23 · tools 8</sub> | **✗ 39s · 0.72¢**<br><sub>agent 26 · tools 13</sub> |
| app-qa-01 | 17s · 0.63¢<br><sub>agent 13 · tools 4</sub> | 21s · 0.46¢<br><sub>agent 14 · tools 7</sub> | 24s · 0.60¢<br><sub>agent 19 · tools 5</sub> |
| calendar-02 | 44s · 0.87¢<br><sub>agent 22 · tools 22</sub> | 38s · 0.61¢<br><sub>agent 17 · tools 21</sub> | 22s · 0.61¢<br><sub>agent 16 · tools 6</sub> |
| catalog-to-draft-05 | 88s · 1.44¢<br><sub>agent 38 · tools 50</sub> | 93s · 1.75¢<br><sub>agent 42 · tools 51</sub> | 63s · 1.45¢<br><sub>agent 37 · tools 26</sub> |
| collect-rows-03 | 37s · 1.14¢<br><sub>agent 30 · tools 7</sub> | 27s · 0.58¢<br><sub>agent 19 · tools 8</sub> | 41s · 0.74¢<br><sub>agent 24 · tools 17</sub> |
| coursework-03 | 15s · 0.50¢<br><sub>agent 7 · tools 8</sub> | 18s · 0.70¢<br><sub>agent 9 · tools 9</sub> | 16s · 0.72¢<br><sub>agent 9 · tools 7</sub> |
| coursework-07 | 20s · 0.64¢<br><sub>agent 12 · tools 8</sub> | 22s · 0.66¢<br><sub>agent 13 · tools 9</sub> | 22s · 0.67¢<br><sub>agent 13 · tools 9</sub> |
| dashboards-02 | 28s · 0.48¢<br><sub>agent 17 · tools 11</sub> | 26s · 0.49¢<br><sub>agent 13 · tools 13</sub> | 27s · 0.49¢<br><sub>agent 15 · tools 12</sub> |
| docs-sheets-05 | 18s · 0.46¢<br><sub>agent 13 · tools 5</sub> | 16s · 0.45¢<br><sub>agent 11 · tools 5</sub> | 27s · 0.71¢<br><sub>agent 21 · tools 6</sub> |
| docs-sheets-06 | 40s · 0.69¢<br><sub>agent 21 · tools 19</sub> | 41s · 0.74¢<br><sub>agent 22 · tools 19</sub> | 43s · 0.83¢<br><sub>agent 23 · tools 20</sub> |
| email-03 | 72s · 2.13¢<br><sub>agent 56 · tools 16</sub> | 33s · 0.84¢<br><sub>agent 24 · tools 9</sub> | 37s · 1.09¢<br><sub>agent 28 · tools 9</sub> |
| email-08 | 29s · 0.84¢<br><sub>agent 23 · tools 6</sub> | 36s · 0.93¢<br><sub>agent 29 · tools 7</sub> | 28s · 0.64¢<br><sub>agent 21 · tools 7</sub> |
| grocery-cart-03 | 92s · 1.43¢<br><sub>agent 32 · tools 60</sub> | 103s · 1.29¢<br><sub>agent 34 · tools 69</sub> | 97s · 2.32¢<br><sub>agent 34 · tools 63</sub> |
| job-apply-04 | 25s · 0.80¢<br><sub>agent 15 · tools 10</sub> | 21s · 0.84¢<br><sub>agent 13 · tools 8</sub> | 23s · 0.72¢<br><sub>agent 14 · tools 9</sub> |
| job-apply-07 | 24s · 0.59¢<br><sub>agent 12 · tools 12</sub> | 30s · 0.73¢<br><sub>agent 19 · tools 11</sub> | 36s · 0.87¢<br><sub>agent 21 · tools 15</sub> |
| job-apply-08 | 42s · 1.35¢<br><sub>agent 27 · tools 15</sub> | 28s · 1.06¢<br><sub>agent 19 · tools 9</sub> | 32s · 1.39¢<br><sub>agent 21 · tools 11</sub> |
| job-search-06 | 20s · 0.58¢<br><sub>agent 11 · tools 9</sub> | 16s · 0.39¢<br><sub>agent 9 · tools 7</sub> | 22s · 0.55¢<br><sub>agent 10 · tools 12</sub> |
| job-search-12 | 75s · 1.79¢<br><sub>agent 40 · tools 35</sub> | 109s · 1.92¢<br><sub>agent 46 · tools 63</sub> | 59s · 1.53¢<br><sub>agent 38 · tools 21</sub> |
| job-search-13 | 71s · 2.14¢<br><sub>agent 43 · tools 28</sub> | 77s · 2.16¢<br><sub>agent 43 · tools 34</sub> | 176s · 12.00¢<br><sub>agent 100 · tools 76</sub> |
| lead-research-01 | 18s · 0.74¢<br><sub>agent 14 · tools 4</sub> | 21s · 0.92¢<br><sub>agent 16 · tools 5</sub> | 21s · 0.66¢<br><sub>agent 14 · tools 7</sub> |
| lead-research-09 | 44s · 1.04¢<br><sub>agent 24 · tools 20</sub> | 34s · 0.94¢<br><sub>agent 20 · tools 14</sub> | 40s · 0.86¢<br><sub>agent 20 · tools 20</sub> |
| listings-filter-07 | 66s · 2.25¢<br><sub>agent 40 · tools 26</sub> | 77s · 2.45¢<br><sub>agent 42 · tools 35</sub> | 87s · 2.38¢<br><sub>agent 40 · tools 47</sub> |
| long-forms-01 | 23s · 0.54¢<br><sub>agent 15 · tools 8</sub> | 20s · 0.50¢<br><sub>agent 13 · tools 7</sub> | 21s · 0.47¢<br><sub>agent 13 · tools 8</sub> |
| maps-places-01 | **✗ 69s · 1.02¢**<br><sub>agent 27 · tools 42</sub> | 63s · 1.85¢<br><sub>agent 38 · tools 25</sub> | 80s · 1.70¢<br><sub>agent 40 · tools 40</sub> |
| maps-places-02 | 47s · 1.11¢<br><sub>agent 27 · tools 20</sub> | 36s · 0.69¢<br><sub>agent 17 · tools 19</sub> | 46s · 0.61¢<br><sub>agent 16 · tools 30</sub> |
| price-compare-03 | 192s · 6.39¢<br><sub>agent 109 · tools 83</sub> | **✗ 307s · 15.60¢**<br><sub>agent 146 · tools 161</sub> | 157s · 3.50¢<br><sub>agent 75 · tools 82</sub> |
| price-compare-07 | 162s · 5.89¢<br><sub>agent 77 · tools 85</sub> | 162s · 6.48¢<br><sub>agent 75 · tools 87</sub> | **✗ 141s · 4.84¢**<br><sub>agent 70 · tools 71</sub> |
| research-lookup-01 | 54s · 1.25¢<br><sub>agent 35 · tools 19</sub> | 37s · 0.73¢<br><sub>agent 23 · tools 14</sub> | 43s · 0.90¢<br><sub>agent 24 · tools 19</sub> |
| research-lookup-07 | 14s · 0.30¢<br><sub>agent 8 · tools 6</sub> | 18s · 0.41¢<br><sub>agent 12 · tools 6</sub> | 22s · 0.33¢<br><sub>agent 10 · tools 12</sub> |
| research-lookup-12 | 13s · 0.57¢<br><sub>agent 8 · tools 5</sub> | 14s · 0.59¢<br><sub>agent 10 · tools 4</sub> | 15s · 0.52¢<br><sub>agent 9 · tools 6</sub> |
| shop-filter-04 | 62s · 2.41¢<br><sub>agent 32 · tools 30</sub> | 58s · 2.76¢<br><sub>agent 29 · tools 29</sub> | 74s · 3.50¢<br><sub>agent 47 · tools 27</sub> |
| shop-filter-07 | 128s · 3.17¢<br><sub>agent 81 · tools 47</sub> | 80s · 2.36¢<br><sub>agent 39 · tools 41</sub> | 124s · 3.36¢<br><sub>agent 69 · tools 55</sub> |
| social-read-draft-04 | **✗ 87s · 1.17¢**<br><sub>agent 29 · tools 58</sub> | 27s · 0.65¢<br><sub>agent 14 · tools 13</sub> | 30s · 0.72¢<br><sub>agent 18 · tools 12</sub> |
| social-read-draft-05 | 35s · 0.83¢<br><sub>agent 27 · tools 8</sub> | 46s · 0.96¢<br><sub>agent 29 · tools 17</sub> | 46s · 0.73¢<br><sub>agent 22 · tools 24</sub> |
| summarize-media-04 | 41s · 1.16¢<br><sub>agent 27 · tools 14</sub> | 44s · 1.12¢<br><sub>agent 34 · tools 10</sub> | 39s · 1.06¢<br><sub>agent 29 · tools 10</sub> |
| travel-search-04 | 32s · 0.61¢<br><sub>agent 14 · tools 18</sub> | 30s · 0.64¢<br><sub>agent 16 · tools 14</sub> | 31s · 0.60¢<br><sub>agent 13 · tools 18</sub> |
| travel-search-07 | 88s · 2.61¢<br><sub>agent 58 · tools 30</sub> | 70s · 1.96¢<br><sub>agent 43 · tools 27</sub> | 99s · 2.78¢<br><sub>agent 62 · tools 37</sub> |
| web-app-records-05 | 112s · 2.77¢<br><sub>agent 54 · tools 58</sub> | **✗ 20s · 0.26¢**<br><sub>agent 6 · tools 14</sub> | 205s · 5.58¢<br><sub>agent 106 · tools 99</sub> |
| web-app-records-06 | 41s · 0.94¢<br><sub>agent 22 · tools 19</sub> | 30s · 0.48¢<br><sub>agent 13 · tools 17</sub> | 35s · 0.59¢<br><sub>agent 16 · tools 19</sub> |

### Sonnet 5.6

| Task | Run 1 | Run 2 | Run 3 |
| --- | --: | --: | --: |
| account-chores-02 | 40s · 14.86¢<br><sub>agent 27 · tools 13</sub> | 32s · 10.19¢<br><sub>agent 21 · tools 11</sub> | 35s · 10.84¢<br><sub>agent 24 · tools 11</sub> |
| account-chores-04 | 25s · 7.99¢<br><sub>agent 17 · tools 8</sub> | 21s · 5.77¢<br><sub>agent 14 · tools 7</sub> | 25s · 7.47¢<br><sub>agent 18 · tools 7</sub> |
| app-qa-01 | 19s · 11.00¢<br><sub>agent 15 · tools 4</sub> | 20s · 6.80¢<br><sub>agent 16 · tools 4</sub> | 20s · 7.13¢<br><sub>agent 16 · tools 4</sub> |
| calendar-02 | 25s · 10.52¢<br><sub>agent 18 · tools 7</sub> | 28s · 10.60¢<br><sub>agent 21 · tools 7</sub> | 24s · 8.16¢<br><sub>agent 17 · tools 7</sub> |
| catalog-to-draft-05 | 48s · 33.45¢<br><sub>agent 23 · tools 25</sub> | 46s · 23.68¢<br><sub>agent 22 · tools 24</sub> | 54s · 26.32¢<br><sub>agent 25 · tools 29</sub> |
| collect-rows-03 | 28s · 12.36¢<br><sub>agent 22 · tools 6</sub> | 34s · 9.16¢<br><sub>agent 27 · tools 7</sub> | 31s · 9.34¢<br><sub>agent 26 · tools 5</sub> |
| coursework-03 | 20s · 14.21¢<br><sub>agent 13 · tools 7</sub> | 19s · 11.80¢<br><sub>agent 12 · tools 7</sub> | 20s · 13.41¢<br><sub>agent 11 · tools 9</sub> |
| coursework-07 | 24s · 10.48¢<br><sub>agent 15 · tools 9</sub> | 23s · 9.99¢<br><sub>agent 15 · tools 8</sub> | 21s · 10.10¢<br><sub>agent 14 · tools 7</sub> |
| dashboards-02 | 23s · 6.87¢<br><sub>agent 9 · tools 14</sub> | 23s · 6.71¢<br><sub>agent 11 · tools 12</sub> | 20s · 8.31¢<br><sub>agent 9 · tools 11</sub> |
| docs-sheets-05 | 16s · 5.50¢<br><sub>agent 13 · tools 3</sub> | 11s · 4.25¢<br><sub>agent 9 · tools 2</sub> | 15s · 3.74¢<br><sub>agent 11 · tools 4</sub> |
| docs-sheets-06 | 39s · 16.94¢<br><sub>agent 21 · tools 18</sub> | 41s · 13.83¢<br><sub>agent 21 · tools 20</sub> | 39s · 13.57¢<br><sub>agent 21 · tools 18</sub> |
| email-03 | 40s · 15.85¢<br><sub>agent 30 · tools 10</sub> | 46s · 18.21¢<br><sub>agent 32 · tools 14</sub> | 38s · 13.75¢<br><sub>agent 26 · tools 12</sub> |
| email-08 | 38s · 13.09¢<br><sub>agent 29 · tools 9</sub> | 33s · 11.21¢<br><sub>agent 24 · tools 9</sub> | 40s · 12.57¢<br><sub>agent 26 · tools 14</sub> |
| grocery-cart-03 | 76s · 19.23¢<br><sub>agent 25 · tools 51</sub> | **✗ 88s · 25.65¢**<br><sub>agent 28 · tools 60</sub> | 89s · 22.79¢<br><sub>agent 33 · tools 56</sub> |
| job-apply-04 | 27s · 10.87¢<br><sub>agent 19 · tools 8</sub> | 25s · 11.67¢<br><sub>agent 17 · tools 8</sub> | 26s · 13.98¢<br><sub>agent 18 · tools 8</sub> |
| job-apply-07 | 42s · 14.08¢<br><sub>agent 26 · tools 16</sub> | 49s · 14.74¢<br><sub>agent 33 · tools 16</sub> | 36s · 11.27¢<br><sub>agent 20 · tools 16</sub> |
| job-apply-08 | 41s · 17.70¢<br><sub>agent 26 · tools 15</sub> | 42s · 14.08¢<br><sub>agent 28 · tools 14</sub> | 33s · 12.44¢<br><sub>agent 24 · tools 9</sub> |
| job-search-06 | 19s · 11.55¢<br><sub>agent 12 · tools 7</sub> | 21s · 9.01¢<br><sub>agent 14 · tools 7</sub> | 21s · 11.30¢<br><sub>agent 12 · tools 9</sub> |
| job-search-12 | 47s · 15.01¢<br><sub>agent 29 · tools 18</sub> | 52s · 15.78¢<br><sub>agent 31 · tools 21</sub> | 45s · 15.14¢<br><sub>agent 28 · tools 17</sub> |
| job-search-13 | 61s · 22.58¢<br><sub>agent 26 · tools 35</sub> | 88s · 37.59¢<br><sub>agent 46 · tools 42</sub> | 67s · 27.55¢<br><sub>agent 34 · tools 33</sub> |
| lead-research-01 | 16s · 8.57¢<br><sub>agent 12 · tools 4</sub> | 17s · 8.63¢<br><sub>agent 13 · tools 4</sub> | 19s · 9.12¢<br><sub>agent 14 · tools 5</sub> |
| lead-research-09 | 39s · 10.55¢<br><sub>agent 20 · tools 19</sub> | 40s · 16.67¢<br><sub>agent 23 · tools 17</sub> | 42s · 17.15¢<br><sub>agent 25 · tools 17</sub> |
| listings-filter-07 | **✗ 47s · 20.72¢**<br><sub>agent 22 · tools 25</sub> | 54s · 20.27¢<br><sub>agent 28 · tools 26</sub> | 45s · 19.19¢<br><sub>agent 20 · tools 25</sub> |
| long-forms-01 | 18s · 5.12¢<br><sub>agent 12 · tools 6</sub> | 17s · 4.71¢<br><sub>agent 11 · tools 6</sub> | 19s · 5.51¢<br><sub>agent 13 · tools 6</sub> |
| maps-places-01 | **✗ 224s · 29.59¢**<br><sub>agent 64 · tools 160</sub> | 241s · 22.85¢<br><sub>agent 43 · tools 198</sub> | 52s · 14.77¢<br><sub>agent 26 · tools 26</sub> |
| maps-places-02 | 42s · 19.14¢<br><sub>agent 22 · tools 20</sub> | 51s · 20.49¢<br><sub>agent 25 · tools 26</sub> | 39s · 16.34¢<br><sub>agent 19 · tools 20</sub> |
| price-compare-03 | 104s · 34.66¢<br><sub>agent 40 · tools 64</sub> | 106s · 30.55¢<br><sub>agent 52 · tools 54</sub> | 97s · 27.80¢<br><sub>agent 45 · tools 52</sub> |
| price-compare-07 | 92s · 45.57¢<br><sub>agent 42 · tools 50</sub> | 99s · 54.51¢<br><sub>agent 52 · tools 47</sub> | 112s · 47.50¢<br><sub>agent 57 · tools 55</sub> |
| research-lookup-01 | 47s · 22.95¢<br><sub>agent 28 · tools 19</sub> | 56s · 21.83¢<br><sub>agent 29 · tools 27</sub> | 39s · 19.42¢<br><sub>agent 21 · tools 18</sub> |
| research-lookup-07 | 13s · 7.42¢<br><sub>agent 8 · tools 5</sub> | 15s · 5.67¢<br><sub>agent 10 · tools 5</sub> | 11s · 7.64¢<br><sub>agent 6 · tools 5</sub> |
| research-lookup-12 | 18s · 10.49¢<br><sub>agent 14 · tools 4</sub> | 16s · 9.37¢<br><sub>agent 11 · tools 5</sub> | 18s · 10.83¢<br><sub>agent 11 · tools 7</sub> |
| shop-filter-04 | 71s · 34.01¢<br><sub>agent 41 · tools 30</sub> | 85s · 36.18¢<br><sub>agent 49 · tools 36</sub> | 81s · 38.20¢<br><sub>agent 47 · tools 34</sub> |
| shop-filter-07 | 78s · 32.57¢<br><sub>agent 36 · tools 42</sub> | 78s · 35.00¢<br><sub>agent 41 · tools 37</sub> | 70s · 32.58¢<br><sub>agent 32 · tools 38</sub> |
| social-read-draft-04 | 75s · 11.67¢<br><sub>agent 24 · tools 51</sub> | 70s · 10.86¢<br><sub>agent 25 · tools 45</sub> | 52s · 8.49¢<br><sub>agent 23 · tools 29</sub> |
| social-read-draft-05 | 24s · 12.25¢<br><sub>agent 19 · tools 5</sub> | 37s · 15.66¢<br><sub>agent 29 · tools 8</sub> | 21s · 8.24¢<br><sub>agent 16 · tools 5</sub> |
| summarize-media-04 | 25s · 10.86¢<br><sub>agent 16 · tools 9</sub> | 19s · 10.13¢<br><sub>agent 13 · tools 6</sub> | 22s · 10.48¢<br><sub>agent 16 · tools 6</sub> |
| travel-search-04 | 94s · 21.29¢<br><sub>agent 48 · tools 46</sub> | 79s · 20.76¢<br><sub>agent 46 · tools 33</sub> | 45s · 13.22¢<br><sub>agent 23 · tools 22</sub> |
| travel-search-07 | 107s · 35.70¢<br><sub>agent 47 · tools 60</sub> | 108s · 31.60¢<br><sub>agent 52 · tools 56</sub> | 101s · 35.86¢<br><sub>agent 51 · tools 50</sub> |
| web-app-records-05 | 73s · 25.35¢<br><sub>agent 30 · tools 43</sub> | 86s · 29.88¢<br><sub>agent 34 · tools 52</sub> | 59s · 21.97¢<br><sub>agent 23 · tools 36</sub> |
| web-app-records-06 | 66s · 15.20¢<br><sub>agent 17 · tools 49</sub> | 33s · 12.05¢<br><sub>agent 15 · tools 18</sub> | 33s · 11.37¢<br><sub>agent 16 · tools 17</sub> |

### Opus 5.6

| Task | Run 1 | Run 2 | Run 3 |
| --- | --: | --: | --: |
| account-chores-02 | 27s · 20.58¢<br><sub>agent 17 · tools 10</sub> | 24s · 13.82¢<br><sub>agent 16 · tools 8</sub> | 32s · 13.87¢<br><sub>agent 23 · tools 9</sub> |
| account-chores-04 | 26s · 17.87¢<br><sub>agent 16 · tools 10</sub> | 32s · 15.16¢<br><sub>agent 23 · tools 9</sub> | 26s · 11.70¢<br><sub>agent 15 · tools 11</sub> |
| app-qa-01 | 17s · 18.91¢<br><sub>agent 12 · tools 5</sub> | 17s · 11.10¢<br><sub>agent 13 · tools 4</sub> | 24s · 12.33¢<br><sub>agent 14 · tools 10</sub> |
| calendar-02 | 19s · 13.26¢<br><sub>agent 13 · tools 6</sub> | 26s · 13.56¢<br><sub>agent 13 · tools 13</sub> | 19s · 12.13¢<br><sub>agent 12 · tools 7</sub> |
| catalog-to-draft-05 | 58s · 32.30¢<br><sub>agent 30 · tools 28</sub> | 67s · 33.61¢<br><sub>agent 30 · tools 37</sub> | 64s · 32.73¢<br><sub>agent 32 · tools 32</sub> |
| collect-rows-03 | 36s · 23.30¢<br><sub>agent 31 · tools 5</sub> | 36s · 16.31¢<br><sub>agent 31 · tools 5</sub> | 37s · 17.56¢<br><sub>agent 33 · tools 4</sub> |
| coursework-03 | 21s · 29.50¢<br><sub>agent 13 · tools 8</sub> | 46s · 26.05¢<br><sub>agent 18 · tools 28</sub> | 26s · 28.56¢<br><sub>agent 17 · tools 9</sub> |
| coursework-07 | 24s · 20.59¢<br><sub>agent 13 · tools 11</sub> | 20s · 19.70¢<br><sub>agent 13 · tools 7</sub> | 22s · 20.77¢<br><sub>agent 15 · tools 7</sub> |
| dashboards-02 | 25s · 13.07¢<br><sub>agent 11 · tools 14</sub> | 25s · 17.26¢<br><sub>agent 10 · tools 15</sub> | 25s · 12.68¢<br><sub>agent 13 · tools 12</sub> |
| docs-sheets-05 | 12s · 11.97¢<br><sub>agent 9 · tools 3</sub> | 12s · 8.30¢<br><sub>agent 9 · tools 3</sub> | 15s · 11.44¢<br><sub>agent 11 · tools 4</sub> |
| docs-sheets-06 | 57s · 30.25¢<br><sub>agent 34 · tools 23</sub> | 43s · 28.89¢<br><sub>agent 22 · tools 21</sub> | 41s · 24.99¢<br><sub>agent 20 · tools 21</sub> |
| email-03 | 25s · 22.60¢<br><sub>agent 16 · tools 9</sub> | **✗ 34s · 30.20¢**<br><sub>agent 22 · tools 12</sub> | 37s · 29.02¢<br><sub>agent 26 · tools 11</sub> |
| email-08 | 31s · 15.75¢<br><sub>agent 20 · tools 11</sub> | 44s · 24.40¢<br><sub>agent 30 · tools 14</sub> | 40s · 20.49¢<br><sub>agent 29 · tools 11</sub> |
| grocery-cart-03 | 100s · 52.12¢<br><sub>agent 42 · tools 58</sub> | 109s · 41.17¢<br><sub>agent 43 · tools 66</sub> | 87s · 39.17¢<br><sub>agent 33 · tools 54</sub> |
| job-apply-04 | 31s · 20.10¢<br><sub>agent 22 · tools 9</sub> | 27s · 17.75¢<br><sub>agent 19 · tools 8</sub> | 28s · 18.87¢<br><sub>agent 19 · tools 9</sub> |
| job-apply-07 | 34s · 19.42¢<br><sub>agent 19 · tools 15</sub> | 34s · 20.09¢<br><sub>agent 20 · tools 14</sub> | 53s · 26.46¢<br><sub>agent 40 · tools 13</sub> |
| job-apply-08 | 37s · 32.28¢<br><sub>agent 28 · tools 9</sub> | 64s · 50.70¢<br><sub>agent 42 · tools 22</sub> | 50s · 26.62¢<br><sub>agent 32 · tools 18</sub> |
| job-search-06 | 22s · 15.94¢<br><sub>agent 14 · tools 8</sub> | 21s · 17.50¢<br><sub>agent 13 · tools 8</sub> | 20s · 15.15¢<br><sub>agent 14 · tools 6</sub> |
| job-search-12 | 51s · 28.46¢<br><sub>agent 31 · tools 20</sub> | 44s · 31.21¢<br><sub>agent 30 · tools 14</sub> | 46s · 27.32¢<br><sub>agent 31 · tools 15</sub> |
| job-search-13 | 76s · 60.19¢<br><sub>agent 41 · tools 35</sub> | 64s · 55.86¢<br><sub>agent 34 · tools 30</sub> | 81s · 58.79¢<br><sub>agent 45 · tools 36</sub> |
| lead-research-01 | 20s · 9.58¢<br><sub>agent 15 · tools 5</sub> | 19s · 9.52¢<br><sub>agent 15 · tools 4</sub> | 20s · 13.46¢<br><sub>agent 16 · tools 4</sub> |
| lead-research-09 | 38s · 30.48¢<br><sub>agent 21 · tools 17</sub> | 55s · 32.10¢<br><sub>agent 23 · tools 32</sub> | 38s · 30.01¢<br><sub>agent 20 · tools 18</sub> |
| listings-filter-07 | 69s · 41.57¢<br><sub>agent 25 · tools 44</sub> | 98s · 58.60¢<br><sub>agent 34 · tools 64</sub> | 77s · 48.07¢<br><sub>agent 30 · tools 47</sub> |
| long-forms-01 | 24s · 13.86¢<br><sub>agent 15 · tools 9</sub> | 23s · 13.83¢<br><sub>agent 14 · tools 9</sub> | 25s · 14.35¢<br><sub>agent 17 · tools 8</sub> |
| maps-places-01 | 149s · 41.07¢<br><sub>agent 44 · tools 105</sub> | 311s · 57.11¢<br><sub>agent 60 · tools 251</sub> | 166s · 48.37¢<br><sub>agent 51 · tools 115</sub> |
| maps-places-02 | 36s · 22.78¢<br><sub>agent 21 · tools 15</sub> | 42s · 23.92¢<br><sub>agent 21 · tools 21</sub> | 46s · 27.41¢<br><sub>agent 23 · tools 23</sub> |
| price-compare-03 | 128s · 69.32¢<br><sub>agent 44 · tools 84</sub> | 95s · 69.84¢<br><sub>agent 41 · tools 54</sub> | 124s · 84.81¢<br><sub>agent 52 · tools 72</sub> |
| price-compare-07 | 95s · 87.78¢<br><sub>agent 45 · tools 50</sub> | 87s · 91.35¢<br><sub>agent 39 · tools 48</sub> | 86s · 87.30¢<br><sub>agent 38 · tools 48</sub> |
| research-lookup-01 | 55s · 42.50¢<br><sub>agent 29 · tools 26</sub> | 57s · 34.31¢<br><sub>agent 27 · tools 30</sub> | 59s · 46.78¢<br><sub>agent 31 · tools 28</sub> |
| research-lookup-07 | 14s · 17.58¢<br><sub>agent 10 · tools 4</sub> | 12s · 15.71¢<br><sub>agent 8 · tools 4</sub> | 15s · 14.88¢<br><sub>agent 9 · tools 6</sub> |
| research-lookup-12 | 15s · 14.35¢<br><sub>agent 9 · tools 6</sub> | 18s · 13.99¢<br><sub>agent 9 · tools 9</sub> | 16s · 13.25¢<br><sub>agent 9 · tools 7</sub> |
| shop-filter-04 | 72s · 60.42¢<br><sub>agent 41 · tools 31</sub> | 74s · 61.76¢<br><sub>agent 40 · tools 34</sub> | 72s · 59.74¢<br><sub>agent 39 · tools 33</sub> |
| shop-filter-07 | 62s · 52.33¢<br><sub>agent 29 · tools 33</sub> | 71s · 45.37¢<br><sub>agent 34 · tools 37</sub> | 86s · 64.52¢<br><sub>agent 45 · tools 41</sub> |
| social-read-draft-04 | 54s · 14.01¢<br><sub>agent 22 · tools 32</sub> | 80s · 13.16¢<br><sub>agent 20 · tools 60</sub> | 45s · 12.69¢<br><sub>agent 20 · tools 25</sub> |
| social-read-draft-05 | 36s · 22.93¢<br><sub>agent 18 · tools 18</sub> | 34s · 28.38¢<br><sub>agent 21 · tools 13</sub> | 29s · 26.72¢<br><sub>agent 20 · tools 9</sub> |
| summarize-media-04 | 23s · 23.94¢<br><sub>agent 16 · tools 7</sub> | 23s · 25.01¢<br><sub>agent 16 · tools 7</sub> | 23s · 25.05¢<br><sub>agent 17 · tools 6</sub> |
| travel-search-04 | 41s · 18.87¢<br><sub>agent 18 · tools 23</sub> | 39s · 25.81¢<br><sub>agent 27 · tools 12</sub> | 26s · 10.78¢<br><sub>agent 11 · tools 15</sub> |
| travel-search-07 | 118s · 59.65¢<br><sub>agent 45 · tools 73</sub> | 97s · 56.18¢<br><sub>agent 36 · tools 61</sub> | 87s · 46.69¢<br><sub>agent 32 · tools 55</sub> |
| web-app-records-05 | 63s · 37.29¢<br><sub>agent 26 · tools 37</sub> | 70s · 36.13¢<br><sub>agent 29 · tools 41</sub> | 87s · 31.50¢<br><sub>agent 27 · tools 60</sub> |
| web-app-records-06 | 40s · 23.77¢<br><sub>agent 19 · tools 21</sub> | 40s · 21.47¢<br><sub>agent 19 · tools 21</sub> | 34s · 26.28¢<br><sub>agent 16 · tools 18</sub> |
