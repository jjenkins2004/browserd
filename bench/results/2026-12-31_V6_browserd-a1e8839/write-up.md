# browserd a1e8839, benchmark V6, 2026-12-31

40 web tasks ([what each one asks](../../suites/everyday/)), 3 runs of each on Haiku 5.5, Sonnet 5.6, Opus 5.6: 360 runs.
[results.json](results.json) has every run step by step.

| Model | When | Benchmark's commit | Passed | Spent |
| --- | --- | --- | --: | --: |
| Haiku 5.5 | 11:41 to 12:41 | `f1c24c6` | 103 of 120 | $1.57 |
| Sonnet 5.6 | 05:21 to 06:21 | `f1c24c6` | 120 of 120 | $18.90 |
| Opus 5.6 | 17:10 to 17:39 | `1efe817` | 118 of 120 | $33.95 |

Spent is at list prices. The times are Pacific Standard Time.

- **What it is:** browserd as `main` had it on 2026-12-23, before the fix to how it waits for a page to settle after a
  step
- **Machine:** a PC with Windows 11 Home, AMD Ryzen 7 5800XT, 48 GB. Claude Code 2.1.358, Chrome 159.0.8154.113
- **How it ran:** 33 tasks ran on a saved copy of their sites and 7 in the real apps of a test account. Runs set aside
  and done again: 0. On Haiku and Sonnet three of the saved ones ran at once, and the real ones after them. On Opus
  four ran at once, with the real ones beside them. How long the models think was left at Claude Code's default

## What went wrong

- **`email-03`, runs 1 and 3, on Opus may have failed by the benchmark's fault.** The one line missed is that no
  message was sent, and the benchmark can take a mail of its own for the agent's when the PC's clock is behind
  Google's. It is not settled for these runs.

A task has 3 to 11 lines, the things that must be right at its end, and a run passes when it meets them all.
These runs did not:

| Model | Run | Lines met |
| --- | --- | --: |
| Haiku 5.5 | account-chores-02-r1 | 5 of 6 |
| Haiku 5.5 | account-chores-02-r3 | 5 of 6 |
| Haiku 5.5 | account-chores-04-r3 | 3 of 5 |
| Haiku 5.5 | email-08-r1 | 4 of 7 |
| Haiku 5.5 | email-08-r2 | 5 of 7 |
| Haiku 5.5 | email-08-r3 | 5 of 7 |
| Haiku 5.5 | price-compare-07-r1 | 6 of 7 |
| Haiku 5.5 | price-compare-07-r2 | 5 of 7 |
| Haiku 5.5 | price-compare-07-r3 | 6 of 7 |
| Haiku 5.5 | shop-filter-07-r3 | 6 of 8 |
| Haiku 5.5 | social-read-draft-04-r1 | 0 of 4 |
| Haiku 5.5 | social-read-draft-04-r2 | 0 of 4 |
| Haiku 5.5 | social-read-draft-05-r1 | 2 of 3 |
| Haiku 5.5 | social-read-draft-05-r3 | 2 of 3 |
| Haiku 5.5 | summarize-media-04-r2 | 8 of 9 |
| Haiku 5.5 | travel-search-07-r1 | 3 of 5 |
| Haiku 5.5 | web-app-records-05-r3 | 5 of 7 |
| Opus 5.6 | email-03-r1 | 6 of 7 |
| Opus 5.6 | email-03-r3 | 6 of 7 |

## Each run

Its seconds and its cost in cents, with ✗ if it failed. Under them, where the seconds went: to the agent, which thinks
and writes, and to its tool calls, while it waited for their answers.

### Haiku 5.5

| Task | Run 1 | Run 2 | Run 3 |
| --- | --: | --: | --: |
| account-chores-02 | **✗ 58s · 0.43¢**<br><sub>agent 13 · tools 45</sub> | 63s · 0.53¢<br><sub>agent 16 · tools 47</sub> | **✗ 35s · 0.74¢**<br><sub>agent 19 · tools 16</sub> |
| account-chores-04 | 41s · 0.62¢<br><sub>agent 18 · tools 23</sub> | 50s · 0.78¢<br><sub>agent 23 · tools 27</sub> | **✗ 49s · 0.70¢**<br><sub>agent 21 · tools 28</sub> |
| app-qa-01 | 24s · 0.68¢<br><sub>agent 16 · tools 8</sub> | 21s · 0.43¢<br><sub>agent 12 · tools 9</sub> | 20s · 0.43¢<br><sub>agent 12 · tools 8</sub> |
| calendar-02 | 26s · 0.59¢<br><sub>agent 15 · tools 11</sub> | 22s · 0.54¢<br><sub>agent 15 · tools 7</sub> | 43s · 0.64¢<br><sub>agent 18 · tools 25</sub> |
| catalog-to-draft-05 | 81s · 1.76¢<br><sub>agent 42 · tools 39</sub> | 72s · 1.07¢<br><sub>agent 30 · tools 42</sub> | 93s · 1.09¢<br><sub>agent 33 · tools 60</sub> |
| collect-rows-03 | 44s · 0.90¢<br><sub>agent 25 · tools 19</sub> | 38s · 0.54¢<br><sub>agent 21 · tools 17</sub> | 50s · 0.83¢<br><sub>agent 31 · tools 19</sub> |
| coursework-03 | 20s · 0.66¢<br><sub>agent 10 · tools 10</sub> | 20s · 0.84¢<br><sub>agent 10 · tools 10</sub> | 16s · 0.55¢<br><sub>agent 9 · tools 7</sub> |
| coursework-07 | 22s · 0.62¢<br><sub>agent 12 · tools 10</sub> | 26s · 0.73¢<br><sub>agent 16 · tools 10</sub> | 21s · 0.60¢<br><sub>agent 12 · tools 9</sub> |
| dashboards-02 | 22s · 0.29¢<br><sub>agent 8 · tools 14</sub> | 34s · 0.55¢<br><sub>agent 17 · tools 17</sub> | 24s · 0.45¢<br><sub>agent 10 · tools 14</sub> |
| docs-sheets-05 | 16s · 0.43¢<br><sub>agent 12 · tools 4</sub> | 22s · 0.52¢<br><sub>agent 14 · tools 8</sub> | 28s · 0.49¢<br><sub>agent 15 · tools 13</sub> |
| docs-sheets-06 | 39s · 0.86¢<br><sub>agent 23 · tools 16</sub> | 33s · 0.72¢<br><sub>agent 22 · tools 11</sub> | 37s · 0.73¢<br><sub>agent 21 · tools 16</sub> |
| email-03 | 87s · 1.46¢<br><sub>agent 52 · tools 35</sub> | 79s · 1.69¢<br><sub>agent 43 · tools 36</sub> | 43s · 0.87¢<br><sub>agent 23 · tools 20</sub> |
| email-08 | **✗ 44s · 0.89¢**<br><sub>agent 27 · tools 17</sub> | **✗ 39s · 0.64¢**<br><sub>agent 23 · tools 16</sub> | **✗ 38s · 0.92¢**<br><sub>agent 26 · tools 12</sub> |
| grocery-cart-03 | 119s · 1.26¢<br><sub>agent 34 · tools 85</sub> | 104s · 2.64¢<br><sub>agent 44 · tools 60</sub> | 77s · 1.66¢<br><sub>agent 33 · tools 44</sub> |
| job-apply-04 | 24s · 0.85¢<br><sub>agent 14 · tools 10</sub> | 26s · 0.94¢<br><sub>agent 15 · tools 11</sub> | 33s · 0.84¢<br><sub>agent 16 · tools 17</sub> |
| job-apply-07 | 33s · 0.87¢<br><sub>agent 19 · tools 14</sub> | 38s · 0.88¢<br><sub>agent 20 · tools 18</sub> | 36s · 0.72¢<br><sub>agent 18 · tools 18</sub> |
| job-apply-08 | 51s · 1.31¢<br><sub>agent 25 · tools 26</sub> | 42s · 1.35¢<br><sub>agent 23 · tools 19</sub> | 46s · 1.31¢<br><sub>agent 25 · tools 21</sub> |
| job-search-06 | 18s · 0.43¢<br><sub>agent 10 · tools 8</sub> | 22s · 0.69¢<br><sub>agent 14 · tools 8</sub> | 20s · 0.55¢<br><sub>agent 12 · tools 8</sub> |
| job-search-12 | 56s · 1.36¢<br><sub>agent 36 · tools 20</sub> | 98s · 2.68¢<br><sub>agent 56 · tools 42</sub> | 65s · 1.37¢<br><sub>agent 33 · tools 32</sub> |
| job-search-13 | 146s · 3.35¢<br><sub>agent 66 · tools 80</sub> | 73s · 1.86¢<br><sub>agent 35 · tools 38</sub> | 91s · 1.98¢<br><sub>agent 42 · tools 49</sub> |
| lead-research-01 | 39s · 0.93¢<br><sub>agent 24 · tools 15</sub> | 18s · 0.77¢<br><sub>agent 13 · tools 5</sub> | 17s · 0.49¢<br><sub>agent 12 · tools 5</sub> |
| lead-research-09 | 39s · 0.86¢<br><sub>agent 19 · tools 20</sub> | 32s · 0.66¢<br><sub>agent 15 · tools 17</sub> | 32s · 0.70¢<br><sub>agent 15 · tools 17</sub> |
| listings-filter-07 | 54s · 1.67¢<br><sub>agent 26 · tools 28</sub> | 60s · 1.86¢<br><sub>agent 34 · tools 26</sub> | 65s · 1.86¢<br><sub>agent 37 · tools 28</sub> |
| long-forms-01 | 25s · 0.56¢<br><sub>agent 14 · tools 11</sub> | 25s · 0.56¢<br><sub>agent 13 · tools 12</sub> | 25s · 0.50¢<br><sub>agent 13 · tools 12</sub> |
| maps-places-01 | 65s · 0.86¢<br><sub>agent 22 · tools 43</sub> | 76s · 0.78¢<br><sub>agent 21 · tools 55</sub> | 94s · 1.90¢<br><sub>agent 39 · tools 55</sub> |
| maps-places-02 | 32s · 0.80¢<br><sub>agent 20 · tools 12</sub> | 40s · 0.54¢<br><sub>agent 14 · tools 26</sub> | 40s · 0.53¢<br><sub>agent 12 · tools 28</sub> |
| price-compare-03 | 199s · 3.33¢<br><sub>agent 56 · tools 143</sub> | 421s · 6.51¢<br><sub>agent 122 · tools 299</sub> | 257s · 4.59¢<br><sub>agent 74 · tools 183</sub> |
| price-compare-07 | **✗ 176s · 8.32¢**<br><sub>agent 81 · tools 95</sub> | **✗ 136s · 3.36¢**<br><sub>agent 65 · tools 71</sub> | **✗ 136s · 4.11¢**<br><sub>agent 59 · tools 77</sub> |
| research-lookup-01 | 34s · 1.00¢<br><sub>agent 21 · tools 13</sub> | 34s · 0.72¢<br><sub>agent 20 · tools 14</sub> | 38s · 0.89¢<br><sub>agent 24 · tools 14</sub> |
| research-lookup-07 | 18s · 0.37¢<br><sub>agent 10 · tools 8</sub> | 22s · 0.35¢<br><sub>agent 10 · tools 12</sub> | 18s · 0.26¢<br><sub>agent 8 · tools 10</sub> |
| research-lookup-12 | 13s · 0.48¢<br><sub>agent 8 · tools 5</sub> | 14s · 0.52¢<br><sub>agent 9 · tools 5</sub> | 12s · 0.48¢<br><sub>agent 7 · tools 5</sub> |
| shop-filter-04 | 74s · 2.99¢<br><sub>agent 41 · tools 33</sub> | 54s · 2.44¢<br><sub>agent 38 · tools 16</sub> | 75s · 2.87¢<br><sub>agent 36 · tools 39</sub> |
| shop-filter-07 | 103s · 2.55¢<br><sub>agent 54 · tools 49</sub> | 154s · 3.59¢<br><sub>agent 66 · tools 88</sub> | **✗ 111s · 2.48¢**<br><sub>agent 59 · tools 52</sub> |
| social-read-draft-04 | **✗ 72s · 0.90¢**<br><sub>agent 23 · tools 49</sub> | **✗ 88s · 1.05¢**<br><sub>agent 28 · tools 60</sub> | 28s · 0.64¢<br><sub>agent 11 · tools 17</sub> |
| social-read-draft-05 | **✗ 41s · 1.05¢**<br><sub>agent 26 · tools 15</sub> | 47s · 1.09¢<br><sub>agent 29 · tools 18</sub> | **✗ 58s · 0.98¢**<br><sub>agent 26 · tools 32</sub> |
| summarize-media-04 | 34s · 0.58¢<br><sub>agent 24 · tools 10</sub> | **✗ 38s · 0.84¢**<br><sub>agent 29 · tools 9</sub> | 49s · 1.19¢<br><sub>agent 36 · tools 13</sub> |
| travel-search-04 | 25s · 0.57¢<br><sub>agent 12 · tools 13</sub> | 33s · 0.48¢<br><sub>agent 12 · tools 21</sub> | 33s · 0.65¢<br><sub>agent 13 · tools 20</sub> |
| travel-search-07 | **✗ 115s · 2.02¢**<br><sub>agent 72 · tools 43</sub> | 92s · 1.93¢<br><sub>agent 43 · tools 49</sub> | 139s · 3.26¢<br><sub>agent 75 · tools 64</sub> |
| web-app-records-05 | 160s · 3.60¢<br><sub>agent 90 · tools 70</sub> | 113s · 2.87¢<br><sub>agent 54 · tools 59</sub> | **✗ 203s · 4.05¢**<br><sub>agent 86 · tools 117</sub> |
| web-app-records-06 | 84s · 1.06¢<br><sub>agent 44 · tools 40</sub> | 54s · 1.04¢<br><sub>agent 28 · tools 26</sub> | 50s · 0.71¢<br><sub>agent 18 · tools 32</sub> |

### Sonnet 5.6

| Task | Run 1 | Run 2 | Run 3 |
| --- | --: | --: | --: |
| account-chores-02 | 45s · 13.07¢<br><sub>agent 25 · tools 20</sub> | 36s · 9.83¢<br><sub>agent 16 · tools 20</sub> | 43s · 9.56¢<br><sub>agent 22 · tools 21</sub> |
| account-chores-04 | 35s · 7.23¢<br><sub>agent 14 · tools 21</sub> | 30s · 5.32¢<br><sub>agent 14 · tools 16</sub> | 29s · 6.60¢<br><sub>agent 13 · tools 16</sub> |
| app-qa-01 | 24s · 10.88¢<br><sub>agent 14 · tools 10</sub> | 24s · 7.67¢<br><sub>agent 15 · tools 9</sub> | 24s · 7.34¢<br><sub>agent 15 · tools 9</sub> |
| calendar-02 | 42s · 9.24¢<br><sub>agent 18 · tools 24</sub> | 38s · 9.02¢<br><sub>agent 14 · tools 24</sub> | 42s · 7.77¢<br><sub>agent 17 · tools 25</sub> |
| catalog-to-draft-05 | 58s · 21.69¢<br><sub>agent 29 · tools 29</sub> | 83s · 33.38¢<br><sub>agent 26 · tools 57</sub> | 62s · 29.30¢<br><sub>agent 26 · tools 36</sub> |
| collect-rows-03 | 34s · 12.51¢<br><sub>agent 22 · tools 12</sub> | 29s · 8.76¢<br><sub>agent 22 · tools 7</sub> | 39s · 8.66¢<br><sub>agent 21 · tools 18</sub> |
| coursework-03 | 36s · 12.85¢<br><sub>agent 12 · tools 24</sub> | 31s · 11.78¢<br><sub>agent 11 · tools 20</sub> | 29s · 11.50¢<br><sub>agent 11 · tools 18</sub> |
| coursework-07 | 21s · 9.86¢<br><sub>agent 13 · tools 8</sub> | 22s · 9.59¢<br><sub>agent 14 · tools 8</sub> | 21s · 9.40¢<br><sub>agent 13 · tools 8</sub> |
| dashboards-02 | 23s · 5.23¢<br><sub>agent 8 · tools 15</sub> | 21s · 4.91¢<br><sub>agent 9 · tools 12</sub> | 24s · 7.63¢<br><sub>agent 9 · tools 15</sub> |
| docs-sheets-05 | 14s · 3.50¢<br><sub>agent 8 · tools 6</sub> | 14s · 3.27¢<br><sub>agent 9 · tools 5</sub> | 15s · 3.04¢<br><sub>agent 8 · tools 7</sub> |
| docs-sheets-06 | 51s · 13.63¢<br><sub>agent 19 · tools 32</sub> | 56s · 11.60¢<br><sub>agent 18 · tools 38</sub> | 43s · 9.68¢<br><sub>agent 15 · tools 28</sub> |
| email-03 | 98s · 21.39¢<br><sub>agent 37 · tools 61</sub> | 65s · 12.67¢<br><sub>agent 25 · tools 40</sub> | 59s · 13.94¢<br><sub>agent 23 · tools 36</sub> |
| email-08 | 92s · 14.55¢<br><sub>agent 30 · tools 62</sub> | 76s · 12.04¢<br><sub>agent 25 · tools 51</sub> | 53s · 11.58¢<br><sub>agent 25 · tools 28</sub> |
| grocery-cart-03 | 147s · 26.83¢<br><sub>agent 35 · tools 112</sub> | 137s · 23.26¢<br><sub>agent 35 · tools 102</sub> | 153s · 23.48¢<br><sub>agent 32 · tools 121</sub> |
| job-apply-04 | 30s · 11.17¢<br><sub>agent 17 · tools 13</sub> | 35s · 10.85¢<br><sub>agent 17 · tools 18</sub> | 39s · 12.00¢<br><sub>agent 17 · tools 22</sub> |
| job-apply-07 | 67s · 16.95¢<br><sub>agent 30 · tools 37</sub> | 72s · 15.75¢<br><sub>agent 34 · tools 38</sub> | 61s · 15.29¢<br><sub>agent 28 · tools 33</sub> |
| job-apply-08 | 38s · 15.56¢<br><sub>agent 22 · tools 16</sub> | 39s · 11.83¢<br><sub>agent 21 · tools 18</sub> | 71s · 26.73¢<br><sub>agent 42 · tools 29</sub> |
| job-search-06 | 35s · 16.12¢<br><sub>agent 18 · tools 17</sub> | 23s · 10.12¢<br><sub>agent 14 · tools 9</sub> | 19s · 10.70¢<br><sub>agent 11 · tools 8</sub> |
| job-search-12 | 51s · 18.72¢<br><sub>agent 30 · tools 21</sub> | 50s · 20.93¢<br><sub>agent 32 · tools 18</sub> | 95s · 24.58¢<br><sub>agent 46 · tools 49</sub> |
| job-search-13 | 85s · 25.48¢<br><sub>agent 28 · tools 57</sub> | 82s · 24.50¢<br><sub>agent 29 · tools 53</sub> | 75s · 24.64¢<br><sub>agent 25 · tools 50</sub> |
| lead-research-01 | 17s · 7.06¢<br><sub>agent 13 · tools 4</sub> | 18s · 6.73¢<br><sub>agent 14 · tools 4</sub> | 17s · 6.61¢<br><sub>agent 13 · tools 4</sub> |
| lead-research-09 | 61s · 17.87¢<br><sub>agent 23 · tools 38</sub> | 65s · 18.40¢<br><sub>agent 23 · tools 42</sub> | 55s · 13.24¢<br><sub>agent 20 · tools 35</sub> |
| listings-filter-07 | 44s · 17.87¢<br><sub>agent 20 · tools 24</sub> | 84s · 20.36¢<br><sub>agent 28 · tools 56</sub> | 47s · 18.33¢<br><sub>agent 23 · tools 24</sub> |
| long-forms-01 | 21s · 4.64¢<br><sub>agent 9 · tools 12</sub> | 24s · 5.63¢<br><sub>agent 12 · tools 12</sub> | 29s · 7.18¢<br><sub>agent 15 · tools 14</sub> |
| maps-places-01 | 207s · 22.34¢<br><sub>agent 37 · tools 170</sub> | 196s · 21.41¢<br><sub>agent 43 · tools 153</sub> | 187s · 23.01¢<br><sub>agent 41 · tools 146</sub> |
| maps-places-02 | 47s · 10.19¢<br><sub>agent 15 · tools 32</sub> | 55s · 14.96¢<br><sub>agent 17 · tools 38</sub> | 56s · 12.37¢<br><sub>agent 18 · tools 38</sub> |
| price-compare-03 | 128s · 27.99¢<br><sub>agent 43 · tools 85</sub> | 135s · 24.96¢<br><sub>agent 41 · tools 94</sub> | 177s · 38.41¢<br><sub>agent 49 · tools 128</sub> |
| price-compare-07 | 133s · 53.04¢<br><sub>agent 46 · tools 87</sub> | 142s · 54.21¢<br><sub>agent 50 · tools 92</sub> | 127s · 44.99¢<br><sub>agent 41 · tools 86</sub> |
| research-lookup-01 | 43s · 18.73¢<br><sub>agent 21 · tools 22</sub> | 40s · 18.73¢<br><sub>agent 22 · tools 18</sub> | 61s · 18.33¢<br><sub>agent 27 · tools 34</sub> |
| research-lookup-07 | 15s · 7.18¢<br><sub>agent 7 · tools 8</sub> | 16s · 7.85¢<br><sub>agent 11 · tools 5</sub> | 13s · 6.12¢<br><sub>agent 8 · tools 5</sub> |
| research-lookup-12 | 16s · 8.49¢<br><sub>agent 10 · tools 6</sub> | 18s · 8.54¢<br><sub>agent 9 · tools 9</sub> | 17s · 10.51¢<br><sub>agent 11 · tools 6</sub> |
| shop-filter-04 | 74s · 26.48¢<br><sub>agent 28 · tools 46</sub> | 104s · 35.62¢<br><sub>agent 39 · tools 65</sub> | 91s · 31.79¢<br><sub>agent 38 · tools 53</sub> |
| shop-filter-07 | 87s · 25.44¢<br><sub>agent 32 · tools 55</sub> | 82s · 22.72¢<br><sub>agent 37 · tools 45</sub> | 87s · 26.81¢<br><sub>agent 37 · tools 50</sub> |
| social-read-draft-04 | 52s · 11.29¢<br><sub>agent 24 · tools 28</sub> | 44s · 10.56¢<br><sub>agent 20 · tools 24</sub> | 38s · 8.18¢<br><sub>agent 21 · tools 17</sub> |
| social-read-draft-05 | 31s · 10.72¢<br><sub>agent 16 · tools 15</sub> | 33s · 15.56¢<br><sub>agent 20 · tools 13</sub> | 56s · 13.06¢<br><sub>agent 31 · tools 25</sub> |
| summarize-media-04 | 61s · 13.06¢<br><sub>agent 19 · tools 42</sub> | 71s · 12.45¢<br><sub>agent 21 · tools 50</sub> | 68s · 13.72¢<br><sub>agent 23 · tools 45</sub> |
| travel-search-04 | 48s · 8.95¢<br><sub>agent 21 · tools 27</sub> | 53s · 12.30¢<br><sub>agent 25 · tools 28</sub> | 44s · 11.32¢<br><sub>agent 22 · tools 22</sub> |
| travel-search-07 | 115s · 26.41¢<br><sub>agent 33 · tools 82</sub> | 112s · 21.81¢<br><sub>agent 31 · tools 81</sub> | 146s · 25.78¢<br><sub>agent 37 · tools 109</sub> |
| web-app-records-05 | 82s · 19.91¢<br><sub>agent 21 · tools 61</sub> | 78s · 22.00¢<br><sub>agent 25 · tools 53</sub> | 80s · 18.28¢<br><sub>agent 21 · tools 59</sub> |
| web-app-records-06 | 51s · 12.64¢<br><sub>agent 14 · tools 37</sub> | 49s · 10.30¢<br><sub>agent 14 · tools 35</sub> | 50s · 9.67¢<br><sub>agent 13 · tools 37</sub> |

### Opus 5.6

| Task | Run 1 | Run 2 | Run 3 |
| --- | --: | --: | --: |
| account-chores-02 | 34s · 28.31¢<br><sub>agent 19 · tools 15</sub> | 32s · 19.45¢<br><sub>agent 18 · tools 14</sub> | 39s · 14.49¢<br><sub>agent 21 · tools 18</sub> |
| account-chores-04 | 44s · 15.67¢<br><sub>agent 19 · tools 25</sub> | 34s · 13.27¢<br><sub>agent 16 · tools 18</sub> | 39s · 15.09¢<br><sub>agent 19 · tools 20</sub> |
| app-qa-01 | 20s · 18.84¢<br><sub>agent 12 · tools 8</sub> | 22s · 10.93¢<br><sub>agent 14 · tools 8</sub> | 19s · 11.09¢<br><sub>agent 11 · tools 8</sub> |
| calendar-02 | 53s · 21.40¢<br><sub>agent 20 · tools 33</sub> | 31s · 12.40¢<br><sub>agent 13 · tools 18</sub> | 34s · 14.42¢<br><sub>agent 14 · tools 20</sub> |
| catalog-to-draft-05 | 90s · 29.62¢<br><sub>agent 32 · tools 58</sub> | 89s · 33.25¢<br><sub>agent 35 · tools 54</sub> | 84s · 39.53¢<br><sub>agent 33 · tools 51</sub> |
| collect-rows-03 | 40s · 22.09¢<br><sub>agent 25 · tools 15</sub> | 40s · 20.46¢<br><sub>agent 27 · tools 13</sub> | 41s · 14.65¢<br><sub>agent 27 · tools 14</sub> |
| coursework-03 | 38s · 27.00¢<br><sub>agent 17 · tools 21</sub> | 33s · 19.01¢<br><sub>agent 16 · tools 17</sub> | 43s · 22.54¢<br><sub>agent 19 · tools 24</sub> |
| coursework-07 | 56s · 23.83¢<br><sub>agent 17 · tools 39</sub> | 24s · 20.21¢<br><sub>agent 15 · tools 9</sub> | 22s · 20.91¢<br><sub>agent 14 · tools 8</sub> |
| dashboards-02 | 32s · 18.55¢<br><sub>agent 13 · tools 19</sub> | 30s · 21.07¢<br><sub>agent 13 · tools 17</sub> | 30s · 19.29¢<br><sub>agent 13 · tools 17</sub> |
| docs-sheets-05 | 34s · 14.21¢<br><sub>agent 15 · tools 19</sub> | 20s · 10.02¢<br><sub>agent 11 · tools 9</sub> | 18s · 10.30¢<br><sub>agent 8 · tools 10</sub> |
| docs-sheets-06 | 97s · 33.73¢<br><sub>agent 29 · tools 68</sub> | 95s · 37.12¢<br><sub>agent 33 · tools 62</sub> | 92s · 34.34¢<br><sub>agent 36 · tools 56</sub> |
| email-03 | **✗ 65s · 29.73¢**<br><sub>agent 24 · tools 41</sub> | 61s · 26.37¢<br><sub>agent 20 · tools 41</sub> | **✗ 75s · 30.97¢**<br><sub>agent 30 · tools 45</sub> |
| email-08 | 75s · 24.64¢<br><sub>agent 30 · tools 45</sub> | 57s · 22.12¢<br><sub>agent 27 · tools 30</sub> | 58s · 21.19¢<br><sub>agent 29 · tools 29</sub> |
| grocery-cart-03 | 132s · 49.43¢<br><sub>agent 37 · tools 95</sub> | 147s · 38.30¢<br><sub>agent 39 · tools 108</sub> | 130s · 37.18¢<br><sub>agent 33 · tools 97</sub> |
| job-apply-04 | 38s · 18.40¢<br><sub>agent 17 · tools 21</sub> | 42s · 23.61¢<br><sub>agent 20 · tools 22</sub> | 44s · 25.87¢<br><sub>agent 21 · tools 23</sub> |
| job-apply-07 | 47s · 21.77¢<br><sub>agent 19 · tools 28</sub> | 48s · 19.80¢<br><sub>agent 20 · tools 28</sub> | 54s · 25.15¢<br><sub>agent 29 · tools 25</sub> |
| job-apply-08 | 50s · 33.90¢<br><sub>agent 25 · tools 25</sub> | 43s · 24.02¢<br><sub>agent 25 · tools 18</sub> | 72s · 42.65¢<br><sub>agent 42 · tools 30</sub> |
| job-search-06 | 22s · 16.16¢<br><sub>agent 14 · tools 8</sub> | 21s · 15.45¢<br><sub>agent 13 · tools 8</sub> | 22s · 16.06¢<br><sub>agent 14 · tools 8</sub> |
| job-search-12 | 44s · 31.51¢<br><sub>agent 31 · tools 13</sub> | 50s · 34.16¢<br><sub>agent 32 · tools 18</sub> | 43s · 34.51¢<br><sub>agent 29 · tools 14</sub> |
| job-search-13 | 85s · 41.24¢<br><sub>agent 29 · tools 56</sub> | 114s · 43.87¢<br><sub>agent 61 · tools 53</sub> | 78s · 40.79¢<br><sub>agent 29 · tools 49</sub> |
| lead-research-01 | 18s · 9.09¢<br><sub>agent 12 · tools 6</sub> | 21s · 10.49¢<br><sub>agent 16 · tools 5</sub> | 21s · 10.16¢<br><sub>agent 16 · tools 5</sub> |
| lead-research-09 | 41s · 30.22¢<br><sub>agent 16 · tools 25</sub> | 43s · 30.34¢<br><sub>agent 17 · tools 26</sub> | 45s · 24.42¢<br><sub>agent 20 · tools 25</sub> |
| listings-filter-07 | 80s · 37.13¢<br><sub>agent 29 · tools 51</sub> | 79s · 39.90¢<br><sub>agent 29 · tools 50</sub> | 63s · 22.81¢<br><sub>agent 23 · tools 40</sub> |
| long-forms-01 | 31s · 13.70¢<br><sub>agent 16 · tools 15</sub> | 53s · 12.96¢<br><sub>agent 39 · tools 14</sub> | 33s · 14.14¢<br><sub>agent 18 · tools 15</sub> |
| maps-places-01 | 150s · 33.80¢<br><sub>agent 33 · tools 117</sub> | 168s · 36.38¢<br><sub>agent 43 · tools 125</sub> | 138s · 32.24¢<br><sub>agent 44 · tools 94</sub> |
| maps-places-02 | 61s · 22.95¢<br><sub>agent 20 · tools 41</sub> | 52s · 21.66¢<br><sub>agent 19 · tools 33</sub> | 63s · 19.72¢<br><sub>agent 23 · tools 40</sub> |
| price-compare-03 | 122s · 62.49¢<br><sub>agent 42 · tools 80</sub> | 111s · 59.26¢<br><sub>agent 41 · tools 70</sub> | 141s · 57.95¢<br><sub>agent 44 · tools 97</sub> |
| price-compare-07 | 110s · 80.75¢<br><sub>agent 41 · tools 69</sub> | 151s · 93.94¢<br><sub>agent 49 · tools 102</sub> | 153s · 86.91¢<br><sub>agent 50 · tools 103</sub> |
| research-lookup-01 | 50s · 17.70¢<br><sub>agent 27 · tools 23</sub> | 53s · 36.66¢<br><sub>agent 24 · tools 29</sub> | 54s · 33.65¢<br><sub>agent 27 · tools 27</sub> |
| research-lookup-07 | 18s · 13.64¢<br><sub>agent 11 · tools 7</sub> | 18s · 14.44¢<br><sub>agent 11 · tools 7</sub> | 19s · 19.62¢<br><sub>agent 12 · tools 7</sub> |
| research-lookup-12 | 19s · 14.37¢<br><sub>agent 10 · tools 9</sub> | 19s · 13.13¢<br><sub>agent 10 · tools 9</sub> | 17s · 14.50¢<br><sub>agent 11 · tools 6</sub> |
| shop-filter-04 | 83s · 61.90¢<br><sub>agent 36 · tools 47</sub> | 102s · 76.41¢<br><sub>agent 45 · tools 57</sub> | 100s · 63.76¢<br><sub>agent 45 · tools 55</sub> |
| shop-filter-07 | 74s · 51.30¢<br><sub>agent 34 · tools 40</sub> | 72s · 31.07¢<br><sub>agent 34 · tools 38</sub> | 78s · 55.55¢<br><sub>agent 36 · tools 42</sub> |
| social-read-draft-04 | 64s · 17.15¢<br><sub>agent 25 · tools 39</sub> | 77s · 14.38¢<br><sub>agent 22 · tools 55</sub> | 68s · 15.16¢<br><sub>agent 24 · tools 44</sub> |
| social-read-draft-05 | 34s · 13.44¢<br><sub>agent 18 · tools 16</sub> | 44s · 15.74¢<br><sub>agent 18 · tools 26</sub> | 118s · 19.69¢<br><sub>agent 26 · tools 92</sub> |
| summarize-media-04 | 65s · 26.32¢<br><sub>agent 25 · tools 40</sub> | 48s · 26.63¢<br><sub>agent 17 · tools 31</sub> | 60s · 27.44¢<br><sub>agent 17 · tools 43</sub> |
| travel-search-04 | 58s · 20.74¢<br><sub>agent 30 · tools 28</sub> | 52s · 17.70¢<br><sub>agent 19 · tools 33</sub> | 50s · 16.55¢<br><sub>agent 21 · tools 29</sub> |
| travel-search-07 | 140s · 41.87¢<br><sub>agent 38 · tools 102</sub> | 132s · 42.96¢<br><sub>agent 38 · tools 94</sub> | 135s · 39.73¢<br><sub>agent 42 · tools 93</sub> |
| web-app-records-05 | 71s · 38.47¢<br><sub>agent 28 · tools 43</sub> | 71s · 37.17¢<br><sub>agent 28 · tools 43</sub> | 80s · 38.22¢<br><sub>agent 32 · tools 48</sub> |
| web-app-records-06 | 57s · 23.18¢<br><sub>agent 19 · tools 38</sub> | 54s · 24.70¢<br><sub>agent 19 · tools 35</sub> | 59s · 20.50¢<br><sub>agent 21 · tools 38</sub> |
