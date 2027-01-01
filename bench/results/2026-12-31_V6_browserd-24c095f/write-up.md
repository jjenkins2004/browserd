# browserd 24c095f, benchmark V6, 2026-12-31

40 web tasks ([what each one asks](../../suites/everyday/)), 3 runs of each on Haiku 5.5, Sonnet 5.6, Opus 5.6: 360 runs.
[results.json](results.json) has every run step by step.

| Model | When | Benchmark's commit | Passed | Spent |
| --- | --- | --- | --: | --: |
| Haiku 5.5 | 09:42 to 10:35 | `f1c24c6` | 106 of 120 | $1.38 |
| Sonnet 5.6 | 03:37 to 04:22 | `1a0357d` | 118 of 120 | $14.46 |
| Opus 5.6 | 16:17 to 16:42 | `1efe817` | 119 of 120 | $29.25 |

Spent is at list prices. The times are Pacific Standard Time.

- **What it is:** browserd on branch `new-model-fixes`: the fix to how it waits for a page to settle after a step, 16
  kinds of step in place of 22, a page's text printed shorter, screenshots at half size, and the agent told to read
  text before it takes a picture
- **Machine:** a PC with Windows 11 Home, AMD Ryzen 7 5800XT, 48 GB. Claude Code 2.1.358, Chrome 159.0.8154.113
- **How it ran:** 33 tasks ran on a saved copy of their sites and 7 in the real apps of a test account. Runs set aside
  and done again: 0. On Haiku and Sonnet three of the saved ones ran at once, and the real ones after them. On Opus
  four ran at once, with the real ones beside them. How long the models think was left at Claude Code's default

## What went wrong

Nothing but the runs below.

A task has 3 to 11 lines, the things that must be right at its end, and a run passes when it meets them all.
These runs did not:

| Model | Run | Lines met |
| --- | --- | --: |
| Haiku 5.5 | account-chores-02-r1 | 5 of 6 |
| Haiku 5.5 | account-chores-02-r2 | 5 of 6 |
| Haiku 5.5 | account-chores-02-r3 | 5 of 6 |
| Haiku 5.5 | account-chores-04-r1 | 4 of 5 |
| Haiku 5.5 | account-chores-04-r3 | 4 of 5 |
| Haiku 5.5 | catalog-to-draft-05-r3 | 7 of 8 |
| Haiku 5.5 | email-08-r2 | 6 of 7 |
| Haiku 5.5 | maps-places-01-r1 | 7 of 8 |
| Haiku 5.5 | price-compare-07-r1 | 6 of 7 |
| Haiku 5.5 | price-compare-07-r2 | 6 of 7 |
| Haiku 5.5 | social-read-draft-05-r1 | 2 of 3 |
| Haiku 5.5 | social-read-draft-05-r3 | 2 of 3 |
| Haiku 5.5 | travel-search-07-r3 | 3 of 5 |
| Haiku 5.5 | web-app-records-06-r3 | 6 of 7 |
| Sonnet 5.6 | account-chores-04-r2 | 3 of 5 |
| Sonnet 5.6 | travel-search-07-r3 | 1 of 5 |
| Opus 5.6 | maps-places-01-r1 | 7 of 8 |

## Each run

Its seconds and its cost in cents, with ✗ if it failed. Under them, where the seconds went: to the agent, which thinks
and writes, and to its tool calls, while it waited for their answers.

### Haiku 5.5

| Task | Run 1 | Run 2 | Run 3 |
| --- | --: | --: | --: |
| account-chores-02 | **✗ 20s · 0.50¢**<br><sub>agent 12 · tools 8</sub> | **✗ 18s · 0.34¢**<br><sub>agent 9 · tools 9</sub> | **✗ 33s · 0.48¢**<br><sub>agent 17 · tools 16</sub> |
| account-chores-04 | **✗ 27s · 0.52¢**<br><sub>agent 19 · tools 8</sub> | 19s · 0.34¢<br><sub>agent 12 · tools 7</sub> | **✗ 24s · 0.45¢**<br><sub>agent 16 · tools 8</sub> |
| app-qa-01 | 23s · 0.65¢<br><sub>agent 18 · tools 5</sub> | 17s · 0.39¢<br><sub>agent 13 · tools 4</sub> | 21s · 0.52¢<br><sub>agent 15 · tools 6</sub> |
| calendar-02 | 28s · 0.81¢<br><sub>agent 17 · tools 11</sub> | 21s · 0.50¢<br><sub>agent 15 · tools 6</sub> | 34s · 0.61¢<br><sub>agent 18 · tools 16</sub> |
| catalog-to-draft-05 | 78s · 2.05¢<br><sub>agent 46 · tools 32</sub> | 60s · 1.13¢<br><sub>agent 36 · tools 24</sub> | **✗ 81s · 1.36¢**<br><sub>agent 50 · tools 31</sub> |
| collect-rows-03 | 37s · 0.93¢<br><sub>agent 29 · tools 8</sub> | 39s · 0.86¢<br><sub>agent 33 · tools 6</sub> | 41s · 0.88¢<br><sub>agent 32 · tools 9</sub> |
| coursework-03 | 18s · 0.47¢<br><sub>agent 10 · tools 8</sub> | 20s · 0.50¢<br><sub>agent 12 · tools 8</sub> | 17s · 0.39¢<br><sub>agent 9 · tools 8</sub> |
| coursework-07 | 21s · 0.48¢<br><sub>agent 13 · tools 8</sub> | 21s · 0.48¢<br><sub>agent 12 · tools 9</sub> | 21s · 0.47¢<br><sub>agent 13 · tools 8</sub> |
| dashboards-02 | 28s · 0.53¢<br><sub>agent 17 · tools 11</sub> | 25s · 0.33¢<br><sub>agent 12 · tools 13</sub> | 22s · 0.34¢<br><sub>agent 10 · tools 12</sub> |
| docs-sheets-05 | 26s · 0.46¢<br><sub>agent 15 · tools 11</sub> | 15s · 0.43¢<br><sub>agent 12 · tools 3</sub> | 12s · 0.28¢<br><sub>agent 9 · tools 3</sub> |
| docs-sheets-06 | 56s · 0.86¢<br><sub>agent 26 · tools 30</sub> | 53s · 0.91¢<br><sub>agent 24 · tools 29</sub> | 51s · 0.83¢<br><sub>agent 27 · tools 24</sub> |
| email-03 | 65s · 1.74¢<br><sub>agent 38 · tools 27</sub> | 49s · 1.26¢<br><sub>agent 38 · tools 11</sub> | 39s · 0.99¢<br><sub>agent 29 · tools 10</sub> |
| email-08 | 35s · 0.73¢<br><sub>agent 26 · tools 9</sub> | **✗ 61s · 0.87¢**<br><sub>agent 31 · tools 30</sub> | 32s · 0.61¢<br><sub>agent 21 · tools 11</sub> |
| grocery-cart-03 | 103s · 1.35¢<br><sub>agent 44 · tools 59</sub> | 90s · 1.12¢<br><sub>agent 30 · tools 60</sub> | 75s · 1.12¢<br><sub>agent 28 · tools 47</sub> |
| job-apply-04 | 25s · 0.54¢<br><sub>agent 17 · tools 8</sub> | 23s · 0.62¢<br><sub>agent 14 · tools 9</sub> | 23s · 0.61¢<br><sub>agent 15 · tools 8</sub> |
| job-apply-07 | 33s · 0.74¢<br><sub>agent 22 · tools 11</sub> | 28s · 0.56¢<br><sub>agent 16 · tools 12</sub> | 25s · 0.55¢<br><sub>agent 14 · tools 11</sub> |
| job-apply-08 | 46s · 1.14¢<br><sub>agent 31 · tools 15</sub> | 38s · 0.90¢<br><sub>agent 24 · tools 14</sub> | 48s · 1.34¢<br><sub>agent 33 · tools 15</sub> |
| job-search-06 | 20s · 0.45¢<br><sub>agent 14 · tools 6</sub> | 26s · 0.52¢<br><sub>agent 15 · tools 11</sub> | 20s · 0.41¢<br><sub>agent 13 · tools 7</sub> |
| job-search-12 | 128s · 2.69¢<br><sub>agent 67 · tools 61</sub> | 90s · 1.79¢<br><sub>agent 50 · tools 40</sub> | 71s · 1.31¢<br><sub>agent 39 · tools 32</sub> |
| job-search-13 | 74s · 1.79¢<br><sub>agent 43 · tools 31</sub> | 170s · 5.03¢<br><sub>agent 108 · tools 62</sub> | 75s · 1.87¢<br><sub>agent 40 · tools 35</sub> |
| lead-research-01 | 17s · 0.47¢<br><sub>agent 12 · tools 5</sub> | 26s · 0.62¢<br><sub>agent 21 · tools 5</sub> | 20s · 0.63¢<br><sub>agent 16 · tools 4</sub> |
| lead-research-09 | 29s · 0.51¢<br><sub>agent 15 · tools 14</sub> | 42s · 0.90¢<br><sub>agent 25 · tools 17</sub> | 31s · 0.53¢<br><sub>agent 16 · tools 15</sub> |
| listings-filter-07 | 67s · 1.55¢<br><sub>agent 36 · tools 31</sub> | 57s · 1.27¢<br><sub>agent 30 · tools 27</sub> | 81s · 2.47¢<br><sub>agent 45 · tools 36</sub> |
| long-forms-01 | 25s · 0.59¢<br><sub>agent 18 · tools 7</sub> | 25s · 0.56¢<br><sub>agent 18 · tools 7</sub> | 23s · 0.51¢<br><sub>agent 16 · tools 7</sub> |
| maps-places-01 | **✗ 82s · 0.87¢**<br><sub>agent 25 · tools 57</sub> | 74s · 1.09¢<br><sub>agent 31 · tools 43</sub> | 85s · 1.71¢<br><sub>agent 32 · tools 53</sub> |
| maps-places-02 | 34s · 0.70¢<br><sub>agent 20 · tools 14</sub> | 44s · 0.86¢<br><sub>agent 29 · tools 15</sub> | 50s · 1.23¢<br><sub>agent 36 · tools 14</sub> |
| price-compare-03 | 156s · 4.28¢<br><sub>agent 94 · tools 62</sub> | 158s · 3.18¢<br><sub>agent 87 · tools 71</sub> | 138s · 3.96¢<br><sub>agent 88 · tools 50</sub> |
| price-compare-07 | **✗ 119s · 2.97¢**<br><sub>agent 54 · tools 65</sub> | **✗ 138s · 4.67¢**<br><sub>agent 79 · tools 59</sub> | 114s · 2.72¢<br><sub>agent 47 · tools 67</sub> |
| research-lookup-01 | 34s · 0.69¢<br><sub>agent 21 · tools 13</sub> | 40s · 0.79¢<br><sub>agent 26 · tools 14</sub> | 56s · 1.08¢<br><sub>agent 34 · tools 22</sub> |
| research-lookup-07 | 20s · 0.30¢<br><sub>agent 8 · tools 12</sub> | 17s · 0.33¢<br><sub>agent 11 · tools 6</sub> | 15s · 0.30¢<br><sub>agent 9 · tools 6</sub> |
| research-lookup-12 | 12s · 0.34¢<br><sub>agent 8 · tools 4</sub> | 14s · 0.35¢<br><sub>agent 10 · tools 4</sub> | 15s · 0.39¢<br><sub>agent 11 · tools 4</sub> |
| shop-filter-04 | 46s · 1.27¢<br><sub>agent 21 · tools 25</sub> | 83s · 2.38¢<br><sub>agent 48 · tools 35</sub> | 58s · 1.92¢<br><sub>agent 34 · tools 24</sub> |
| shop-filter-07 | 109s · 3.47¢<br><sub>agent 59 · tools 50</sub> | 145s · 3.60¢<br><sub>agent 88 · tools 57</sub> | 88s · 2.20¢<br><sub>agent 45 · tools 43</sub> |
| social-read-draft-04 | 23s · 0.27¢<br><sub>agent 10 · tools 13</sub> | 24s · 0.27¢<br><sub>agent 11 · tools 13</sub> | 25s · 0.47¢<br><sub>agent 13 · tools 12</sub> |
| social-read-draft-05 | **✗ 33s · 0.87¢**<br><sub>agent 23 · tools 10</sub> | 52s · 1.05¢<br><sub>agent 31 · tools 21</sub> | **✗ 37s · 0.74¢**<br><sub>agent 21 · tools 16</sub> |
| summarize-media-04 | 36s · 0.75¢<br><sub>agent 26 · tools 10</sub> | 31s · 0.91¢<br><sub>agent 21 · tools 10</sub> | 30s · 1.00¢<br><sub>agent 22 · tools 8</sub> |
| travel-search-04 | 29s · 0.60¢<br><sub>agent 16 · tools 13</sub> | 24s · 0.42¢<br><sub>agent 11 · tools 13</sub> | 28s · 0.45¢<br><sub>agent 11 · tools 17</sub> |
| travel-search-07 | 85s · 2.24¢<br><sub>agent 57 · tools 28</sub> | 104s · 2.48¢<br><sub>agent 64 · tools 40</sub> | **✗ 148s · 2.71¢**<br><sub>agent 104 · tools 44</sub> |
| web-app-records-05 | 128s · 2.99¢<br><sub>agent 63 · tools 65</sub> | 132s · 2.93¢<br><sub>agent 69 · tools 63</sub> | 91s · 2.14¢<br><sub>agent 50 · tools 41</sub> |
| web-app-records-06 | 43s · 0.93¢<br><sub>agent 23 · tools 20</sub> | 49s · 0.92¢<br><sub>agent 25 · tools 24</sub> | **✗ 66s · 0.53¢**<br><sub>agent 48 · tools 18</sub> |

### Sonnet 5.6

| Task | Run 1 | Run 2 | Run 3 |
| --- | --: | --: | --: |
| account-chores-02 | 27s · 11.13¢<br><sub>agent 18 · tools 9</sub> | 30s · 7.64¢<br><sub>agent 20 · tools 10</sub> | 35s · 8.64¢<br><sub>agent 24 · tools 11</sub> |
| account-chores-04 | 24s · 5.85¢<br><sub>agent 16 · tools 8</sub> | **✗ 27s · 6.28¢**<br><sub>agent 19 · tools 8</sub> | 25s · 5.59¢<br><sub>agent 18 · tools 7</sub> |
| app-qa-01 | 19s · 9.88¢<br><sub>agent 15 · tools 4</sub> | 18s · 5.04¢<br><sub>agent 14 · tools 4</sub> | 19s · 5.96¢<br><sub>agent 15 · tools 4</sub> |
| calendar-02 | 28s · 8.43¢<br><sub>agent 21 · tools 7</sub> | 25s · 8.20¢<br><sub>agent 18 · tools 7</sub> | 26s · 6.39¢<br><sub>agent 19 · tools 7</sub> |
| catalog-to-draft-05 | 79s · 26.01¢<br><sub>agent 48 · tools 31</sub> | 63s · 20.51¢<br><sub>agent 27 · tools 36</sub> | 49s · 17.47¢<br><sub>agent 27 · tools 22</sub> |
| collect-rows-03 | 29s · 11.96¢<br><sub>agent 24 · tools 5</sub> | 35s · 9.38¢<br><sub>agent 30 · tools 5</sub> | 28s · 7.22¢<br><sub>agent 22 · tools 6</sub> |
| coursework-03 | 17s · 7.61¢<br><sub>agent 10 · tools 7</sub> | 20s · 8.92¢<br><sub>agent 12 · tools 8</sub> | 22s · 11.37¢<br><sub>agent 14 · tools 8</sub> |
| coursework-07 | 25s · 8.32¢<br><sub>agent 16 · tools 9</sub> | 22s · 7.59¢<br><sub>agent 14 · tools 8</sub> | 22s · 6.90¢<br><sub>agent 14 · tools 8</sub> |
| dashboards-02 | 23s · 7.02¢<br><sub>agent 10 · tools 13</sub> | 21s · 5.52¢<br><sub>agent 10 · tools 11</sub> | 20s · 2.78¢<br><sub>agent 8 · tools 12</sub> |
| docs-sheets-05 | 11s · 2.75¢<br><sub>agent 9 · tools 2</sub> | 12s · 3.48¢<br><sub>agent 10 · tools 2</sub> | 12s · 2.34¢<br><sub>agent 10 · tools 2</sub> |
| docs-sheets-06 | 42s · 10.80¢<br><sub>agent 22 · tools 20</sub> | 29s · 7.61¢<br><sub>agent 16 · tools 13</sub> | 39s · 9.87¢<br><sub>agent 21 · tools 18</sub> |
| email-03 | 50s · 13.85¢<br><sub>agent 33 · tools 17</sub> | 40s · 11.27¢<br><sub>agent 25 · tools 15</sub> | 62s · 13.85¢<br><sub>agent 34 · tools 28</sub> |
| email-08 | 30s · 10.21¢<br><sub>agent 20 · tools 10</sub> | 28s · 8.46¢<br><sub>agent 19 · tools 9</sub> | 27s · 8.47¢<br><sub>agent 19 · tools 8</sub> |
| grocery-cart-03 | 77s · 17.13¢<br><sub>agent 25 · tools 52</sub> | 113s · 23.85¢<br><sub>agent 33 · tools 80</sub> | 85s · 18.53¢<br><sub>agent 26 · tools 59</sub> |
| job-apply-04 | 24s · 9.43¢<br><sub>agent 15 · tools 9</sub> | 25s · 8.20¢<br><sub>agent 16 · tools 9</sub> | 23s · 8.06¢<br><sub>agent 15 · tools 8</sub> |
| job-apply-07 | 37s · 11.24¢<br><sub>agent 21 · tools 16</sub> | 39s · 12.44¢<br><sub>agent 24 · tools 15</sub> | 38s · 10.70¢<br><sub>agent 23 · tools 15</sub> |
| job-apply-08 | 28s · 12.31¢<br><sub>agent 19 · tools 9</sub> | 26s · 9.94¢<br><sub>agent 18 · tools 8</sub> | 28s · 13.20¢<br><sub>agent 19 · tools 9</sub> |
| job-search-06 | 20s · 9.41¢<br><sub>agent 13 · tools 7</sub> | 20s · 8.96¢<br><sub>agent 12 · tools 8</sub> | 21s · 8.66¢<br><sub>agent 13 · tools 8</sub> |
| job-search-12 | 50s · 11.46¢<br><sub>agent 31 · tools 19</sub> | 47s · 12.97¢<br><sub>agent 30 · tools 17</sub> | 43s · 9.87¢<br><sub>agent 27 · tools 16</sub> |
| job-search-13 | 64s · 20.82¢<br><sub>agent 35 · tools 29</sub> | 76s · 27.13¢<br><sub>agent 42 · tools 34</sub> | 68s · 25.24¢<br><sub>agent 35 · tools 33</sub> |
| lead-research-01 | 15s · 6.35¢<br><sub>agent 11 · tools 4</sub> | 16s · 5.36¢<br><sub>agent 12 · tools 4</sub> | 15s · 5.98¢<br><sub>agent 11 · tools 4</sub> |
| lead-research-09 | 40s · 9.02¢<br><sub>agent 18 · tools 22</sub> | 39s · 11.26¢<br><sub>agent 20 · tools 19</sub> | 36s · 10.67¢<br><sub>agent 19 · tools 17</sub> |
| listings-filter-07 | 48s · 15.35¢<br><sub>agent 21 · tools 27</sub> | 69s · 19.74¢<br><sub>agent 28 · tools 41</sub> | 57s · 19.23¢<br><sub>agent 31 · tools 26</sub> |
| long-forms-01 | 23s · 6.12¢<br><sub>agent 14 · tools 9</sub> | 20s · 5.52¢<br><sub>agent 13 · tools 7</sub> | 24s · 6.25¢<br><sub>agent 15 · tools 9</sub> |
| maps-places-01 | 157s · 20.73¢<br><sub>agent 43 · tools 114</sub> | 128s · 19.79¢<br><sub>agent 41 · tools 87</sub> | 121s · 15.39¢<br><sub>agent 34 · tools 87</sub> |
| maps-places-02 | 29s · 9.46¢<br><sub>agent 18 · tools 11</sub> | 30s · 10.57¢<br><sub>agent 18 · tools 12</sub> | 46s · 11.78¢<br><sub>agent 24 · tools 22</sub> |
| price-compare-03 | 85s · 23.38¢<br><sub>agent 41 · tools 44</sub> | 99s · 23.61¢<br><sub>agent 43 · tools 56</sub> | 236s · 40.91¢<br><sub>agent 82 · tools 154</sub> |
| price-compare-07 | 83s · 27.84¢<br><sub>agent 37 · tools 46</sub> | 124s · 39.72¢<br><sub>agent 51 · tools 73</sub> | 66s · 20.58¢<br><sub>agent 33 · tools 33</sub> |
| research-lookup-01 | 38s · 15.03¢<br><sub>agent 21 · tools 17</sub> | 34s · 11.11¢<br><sub>agent 19 · tools 15</sub> | 37s · 16.52¢<br><sub>agent 22 · tools 15</sub> |
| research-lookup-07 | 12s · 5.14¢<br><sub>agent 8 · tools 4</sub> | 17s · 5.58¢<br><sub>agent 12 · tools 5</sub> | 12s · 4.62¢<br><sub>agent 8 · tools 4</sub> |
| research-lookup-12 | 21s · 6.35¢<br><sub>agent 9 · tools 12</sub> | 19s · 6.02¢<br><sub>agent 10 · tools 9</sub> | 14s · 5.86¢<br><sub>agent 10 · tools 4</sub> |
| shop-filter-04 | 82s · 22.38¢<br><sub>agent 38 · tools 44</sub> | 75s · 24.22¢<br><sub>agent 39 · tools 36</sub> | 69s · 18.12¢<br><sub>agent 32 · tools 37</sub> |
| shop-filter-07 | 81s · 24.62¢<br><sub>agent 40 · tools 41</sub> | 75s · 22.13¢<br><sub>agent 39 · tools 36</sub> | 83s · 22.60¢<br><sub>agent 42 · tools 41</sub> |
| social-read-draft-04 | 37s · 8.86¢<br><sub>agent 21 · tools 16</sub> | 38s · 7.20¢<br><sub>agent 20 · tools 18</sub> | 48s · 5.87¢<br><sub>agent 19 · tools 29</sub> |
| social-read-draft-05 | 22s · 7.32¢<br><sub>agent 16 · tools 6</sub> | 21s · 7.30¢<br><sub>agent 16 · tools 5</sub> | 33s · 8.34¢<br><sub>agent 21 · tools 12</sub> |
| summarize-media-04 | 29s · 7.96¢<br><sub>agent 16 · tools 13</sub> | 20s · 7.87¢<br><sub>agent 14 · tools 6</sub> | 22s · 8.14¢<br><sub>agent 17 · tools 5</sub> |
| travel-search-04 | 32s · 7.11¢<br><sub>agent 20 · tools 12</sub> | 54s · 12.85¢<br><sub>agent 34 · tools 20</sub> | 54s · 11.32¢<br><sub>agent 31 · tools 23</sub> |
| travel-search-07 | 144s · 19.88¢<br><sub>agent 45 · tools 99</sub> | 75s · 17.74¢<br><sub>agent 35 · tools 40</sub> | **✗ 20s · 2.99¢**<br><sub>agent 10 · tools 10</sub> |
| web-app-records-05 | 67s · 13.91¢<br><sub>agent 26 · tools 41</sub> | 55s · 14.81¢<br><sub>agent 23 · tools 32</sub> | 50s · 13.79¢<br><sub>agent 25 · tools 25</sub> |
| web-app-records-06 | 36s · 9.96¢<br><sub>agent 18 · tools 18</sub> | 33s · 8.52¢<br><sub>agent 16 · tools 17</sub> | 34s · 9.16¢<br><sub>agent 16 · tools 18</sub> |

### Opus 5.6

| Task | Run 1 | Run 2 | Run 3 |
| --- | --: | --: | --: |
| account-chores-02 | 32s · 21.63¢<br><sub>agent 23 · tools 9</sub> | 30s · 15.31¢<br><sub>agent 19 · tools 11</sub> | 29s · 14.69¢<br><sub>agent 20 · tools 9</sub> |
| account-chores-04 | 31s · 17.06¢<br><sub>agent 22 · tools 9</sub> | 28s · 13.16¢<br><sub>agent 19 · tools 9</sub> | 26s · 11.89¢<br><sub>agent 18 · tools 8</sub> |
| app-qa-01 | 23s · 17.64¢<br><sub>agent 14 · tools 9</sub> | 23s · 10.27¢<br><sub>agent 13 · tools 10</sub> | 26s · 11.03¢<br><sub>agent 16 · tools 10</sub> |
| calendar-02 | 37s · 19.54¢<br><sub>agent 21 · tools 16</sub> | 42s · 19.97¢<br><sub>agent 23 · tools 19</sub> | 46s · 20.64¢<br><sub>agent 27 · tools 19</sub> |
| catalog-to-draft-05 | 66s · 29.12¢<br><sub>agent 31 · tools 35</sub> | 71s · 32.97¢<br><sub>agent 36 · tools 35</sub> | 72s · 39.16¢<br><sub>agent 35 · tools 37</sub> |
| collect-rows-03 | 47s · 26.74¢<br><sub>agent 42 · tools 5</sub> | 36s · 14.63¢<br><sub>agent 31 · tools 5</sub> | 36s · 14.88¢<br><sub>agent 31 · tools 5</sub> |
| coursework-03 | 25s · 28.05¢<br><sub>agent 16 · tools 9</sub> | 27s · 17.34¢<br><sub>agent 17 · tools 10</sub> | 25s · 13.77¢<br><sub>agent 16 · tools 9</sub> |
| coursework-07 | 22s · 12.37¢<br><sub>agent 13 · tools 9</sub> | 26s · 17.71¢<br><sub>agent 18 · tools 8</sub> | 24s · 14.03¢<br><sub>agent 16 · tools 8</sub> |
| dashboards-02 | 24s · 11.16¢<br><sub>agent 11 · tools 13</sub> | 23s · 11.43¢<br><sub>agent 10 · tools 13</sub> | 22s · 10.82¢<br><sub>agent 10 · tools 12</sub> |
| docs-sheets-05 | 12s · 9.05¢<br><sub>agent 9 · tools 3</sub> | 11s · 7.06¢<br><sub>agent 8 · tools 3</sub> | 13s · 6.08¢<br><sub>agent 9 · tools 4</sub> |
| docs-sheets-06 | 35s · 19.59¢<br><sub>agent 21 · tools 14</sub> | 38s · 19.02¢<br><sub>agent 22 · tools 16</sub> | 39s · 18.23¢<br><sub>agent 23 · tools 16</sub> |
| email-03 | 34s · 20.57¢<br><sub>agent 22 · tools 12</sub> | 48s · 27.74¢<br><sub>agent 29 · tools 19</sub> | 34s · 20.58¢<br><sub>agent 25 · tools 9</sub> |
| email-08 | 36s · 16.71¢<br><sub>agent 23 · tools 13</sub> | 37s · 17.91¢<br><sub>agent 22 · tools 15</sub> | 34s · 14.56¢<br><sub>agent 20 · tools 14</sub> |
| grocery-cart-03 | 125s · 37.39¢<br><sub>agent 40 · tools 85</sub> | 98s · 33.57¢<br><sub>agent 40 · tools 58</sub> | 90s · 30.68¢<br><sub>agent 37 · tools 53</sub> |
| job-apply-04 | 26s · 15.71¢<br><sub>agent 18 · tools 8</sub> | 28s · 16.66¢<br><sub>agent 19 · tools 9</sub> | 28s · 15.45¢<br><sub>agent 19 · tools 9</sub> |
| job-apply-07 | 43s · 21.39¢<br><sub>agent 26 · tools 17</sub> | 44s · 22.43¢<br><sub>agent 25 · tools 19</sub> | 41s · 19.99¢<br><sub>agent 23 · tools 18</sub> |
| job-apply-08 | 59s · 32.67¢<br><sub>agent 37 · tools 22</sub> | 40s · 22.71¢<br><sub>agent 25 · tools 15</sub> | 41s · 18.56¢<br><sub>agent 27 · tools 14</sub> |
| job-search-06 | 20s · 15.25¢<br><sub>agent 13 · tools 7</sub> | 20s · 13.65¢<br><sub>agent 12 · tools 8</sub> | 19s · 14.41¢<br><sub>agent 12 · tools 7</sub> |
| job-search-12 | 47s · 25.30¢<br><sub>agent 29 · tools 18</sub> | 52s · 25.66¢<br><sub>agent 37 · tools 15</sub> | 48s · 26.50¢<br><sub>agent 30 · tools 18</sub> |
| job-search-13 | 72s · 37.69¢<br><sub>agent 39 · tools 33</sub> | 61s · 36.87¢<br><sub>agent 29 · tools 32</sub> | 66s · 42.59¢<br><sub>agent 36 · tools 30</sub> |
| lead-research-01 | 19s · 11.34¢<br><sub>agent 15 · tools 4</sub> | 19s · 13.96¢<br><sub>agent 14 · tools 5</sub> | 18s · 12.19¢<br><sub>agent 14 · tools 4</sub> |
| lead-research-09 | 32s · 18.09¢<br><sub>agent 15 · tools 17</sub> | 30s · 21.03¢<br><sub>agent 17 · tools 13</sub> | 44s · 27.49¢<br><sub>agent 25 · tools 19</sub> |
| listings-filter-07 | 67s · 32.77¢<br><sub>agent 22 · tools 45</sub> | 66s · 33.94¢<br><sub>agent 21 · tools 45</sub> | 88s · 47.80¢<br><sub>agent 35 · tools 53</sub> |
| long-forms-01 | 19s · 8.98¢<br><sub>agent 13 · tools 6</sub> | 25s · 12.34¢<br><sub>agent 17 · tools 8</sub> | 25s · 11.09¢<br><sub>agent 17 · tools 8</sub> |
| maps-places-01 | **✗ 153s · 61.40¢**<br><sub>agent 80 · tools 73</sub> | 146s · 53.39¢<br><sub>agent 68 · tools 78</sub> | 123s · 35.21¢<br><sub>agent 41 · tools 82</sub> |
| maps-places-02 | 43s · 20.20¢<br><sub>agent 21 · tools 22</sub> | 43s · 20.17¢<br><sub>agent 21 · tools 22</sub> | 39s · 20.71¢<br><sub>agent 24 · tools 15</sub> |
| price-compare-03 | 108s · 66.42¢<br><sub>agent 55 · tools 53</sub> | 128s · 80.61¢<br><sub>agent 55 · tools 73</sub> | 103s · 61.23¢<br><sub>agent 44 · tools 59</sub> |
| price-compare-07 | 82s · 59.17¢<br><sub>agent 38 · tools 44</sub> | 94s · 67.90¢<br><sub>agent 45 · tools 49</sub> | 87s · 60.99¢<br><sub>agent 44 · tools 43</sub> |
| research-lookup-01 | 50s · 24.73¢<br><sub>agent 26 · tools 24</sub> | 57s · 26.54¢<br><sub>agent 29 · tools 28</sub> | 50s · 24.02¢<br><sub>agent 24 · tools 26</sub> |
| research-lookup-07 | 15s · 9.49¢<br><sub>agent 10 · tools 5</sub> | 16s · 9.76¢<br><sub>agent 11 · tools 5</sub> | 18s · 9.29¢<br><sub>agent 10 · tools 8</sub> |
| research-lookup-12 | 22s · 13.34¢<br><sub>agent 9 · tools 13</sub> | 16s · 13.36¢<br><sub>agent 10 · tools 6</sub> | 20s · 17.19¢<br><sub>agent 10 · tools 10</sub> |
| shop-filter-04 | 66s · 33.26¢<br><sub>agent 38 · tools 28</sub> | 66s · 36.85¢<br><sub>agent 40 · tools 26</sub> | 63s · 46.13¢<br><sub>agent 39 · tools 24</sub> |
| shop-filter-07 | 77s · 59.89¢<br><sub>agent 41 · tools 36</sub> | 81s · 42.83¢<br><sub>agent 42 · tools 39</sub> | 65s · 36.01¢<br><sub>agent 33 · tools 32</sub> |
| social-read-draft-04 | 39s · 14.73¢<br><sub>agent 22 · tools 17</sub> | 40s · 12.36¢<br><sub>agent 22 · tools 18</sub> | 56s · 18.26¢<br><sub>agent 28 · tools 28</sub> |
| social-read-draft-05 | 31s · 20.24¢<br><sub>agent 23 · tools 8</sub> | 25s · 12.18¢<br><sub>agent 18 · tools 7</sub> | 24s · 11.79¢<br><sub>agent 17 · tools 7</sub> |
| summarize-media-04 | 23s · 21.34¢<br><sub>agent 15 · tools 8</sub> | 24s · 17.22¢<br><sub>agent 16 · tools 8</sub> | 22s · 24.05¢<br><sub>agent 16 · tools 6</sub> |
| travel-search-04 | 55s · 19.08¢<br><sub>agent 28 · tools 27</sub> | 49s · 17.93¢<br><sub>agent 26 · tools 23</sub> | 41s · 12.23¢<br><sub>agent 18 · tools 23</sub> |
| travel-search-07 | 72s · 37.89¢<br><sub>agent 37 · tools 35</sub> | 113s · 41.47¢<br><sub>agent 46 · tools 67</sub> | 90s · 39.96¢<br><sub>agent 41 · tools 49</sub> |
| web-app-records-05 | 68s · 27.49¢<br><sub>agent 29 · tools 39</sub> | 76s · 28.70¢<br><sub>agent 33 · tools 43</sub> | 103s · 28.02¢<br><sub>agent 31 · tools 72</sub> |
| web-app-records-06 | 40s · 16.86¢<br><sub>agent 18 · tools 22</sub> | 41s · 17.10¢<br><sub>agent 21 · tools 20</sub> | 38s · 15.31¢<br><sub>agent 17 · tools 21</sub> |
