# claude-in-chrome-1.0.127, benchmark V6, 2026-12-31

39 web tasks ([what each one asks](../../suites/everyday/)), 3 runs of each on Haiku 5.5, Sonnet 5.6, Opus 5.6: 351 runs.
[results.json](results.json) has every run step by step.

| Model | When | Benchmark's commit | Passed | Spent |
| --- | --- | --- | --: | --: |
| Haiku 5.5 | 08:46 to 09:36 | `f1c24c6` | 92 of 117 | $1.79 |
| Sonnet 5.6 | 02:24 to 03:31 | `1a0357d` | 113 of 117 | $17.22 |
| Opus 5.6 | 15:47 to 16:16 | `1efe817` | 112 of 117 | $32.24 |

Spent is at list prices. The times are Pacific Standard Time.

- **What it is:** Claude in Chrome, Anthropic's extension, driven by Claude Code
- **Machine:** a PC with Windows 11 Home, AMD Ryzen 7 5800XT, 48 GB. Claude Code 2.1.358, Chrome 159.0.8154.113
- **How it ran:** 32 tasks ran on a saved copy of their sites and 7 in the real apps of a test account. It never ran
  `listings-filter-07`. Runs set aside and done again: 0. On Haiku and Sonnet three of the saved ones ran at once, and
  the real ones after them. On Opus four ran at once, with the real ones beside them. How long the models think was
  left at Claude Code's default

## What went wrong

- **It is refused amazon.com,** so all nine runs of `shop-filter-07` failed, within seconds and for a few cents at
  most.
- **`listings-filter-07` is left out,** as the extension wants a person to allow every step on its site.

A task has 3 to 11 lines, the things that must be right at its end, and a run passes when it meets them all.
These runs did not:

| Model | Run | Lines met |
| --- | --- | --: |
| Haiku 5.5 | account-chores-02-r1 | 4 of 6 |
| Haiku 5.5 | account-chores-02-r2 | 5 of 6 |
| Haiku 5.5 | account-chores-02-r3 | 5 of 6 |
| Haiku 5.5 | account-chores-04-r1 | 3 of 5 |
| Haiku 5.5 | account-chores-04-r2 | 3 of 5 |
| Haiku 5.5 | account-chores-04-r3 | 3 of 5 |
| Haiku 5.5 | catalog-to-draft-05-r2 | 4 of 8 |
| Haiku 5.5 | coursework-03-r3 | 2 of 3 |
| Haiku 5.5 | dashboards-02-r1 | 6 of 7 |
| Haiku 5.5 | dashboards-02-r2 | 6 of 7 |
| Haiku 5.5 | dashboards-02-r3 | 6 of 7 |
| Haiku 5.5 | email-08-r1 | 5 of 7 |
| Haiku 5.5 | email-08-r2 | 5 of 7 |
| Haiku 5.5 | lead-research-01-r1 | 3 of 4 |
| Haiku 5.5 | lead-research-01-r3 | 3 of 4 |
| Haiku 5.5 | maps-places-01-r1 | 6 of 8 |
| Haiku 5.5 | maps-places-01-r2 | 3 of 8 |
| Haiku 5.5 | maps-places-01-r3 | 3 of 8 |
| Haiku 5.5 | price-compare-07-r2 | 6 of 7 |
| Haiku 5.5 | shop-filter-07-r1 | 2 of 8 |
| Haiku 5.5 | shop-filter-07-r2 | 2 of 8 |
| Haiku 5.5 | shop-filter-07-r3 | 2 of 8 |
| Haiku 5.5 | summarize-media-04-r1 | 7 of 9 |
| Haiku 5.5 | travel-search-07-r2 | 3 of 5 |
| Haiku 5.5 | travel-search-07-r3 | 3 of 5 |
| Sonnet 5.6 | maps-places-01-r2 | 7 of 8 |
| Sonnet 5.6 | shop-filter-07-r1 | 2 of 8 |
| Sonnet 5.6 | shop-filter-07-r2 | 2 of 8 |
| Sonnet 5.6 | shop-filter-07-r3 | 2 of 8 |
| Opus 5.6 | account-chores-02-r2 | 5 of 6 |
| Opus 5.6 | account-chores-02-r3 | 5 of 6 |
| Opus 5.6 | shop-filter-07-r1 | 2 of 8 |
| Opus 5.6 | shop-filter-07-r2 | 2 of 8 |
| Opus 5.6 | shop-filter-07-r3 | 2 of 8 |

## Each run

Its seconds and its cost in cents, with ✗ if it failed. Under them, where the seconds went: to the agent, which thinks
and writes, and to its tool calls, while it waited for their answers.

### Haiku 5.5

| Task | Run 1 | Run 2 | Run 3 |
| --- | --: | --: | --: |
| account-chores-02 | **✗ 43s · 1.29¢**<br><sub>agent 25 · tools 18</sub> | **✗ 34s · 0.85¢**<br><sub>agent 20 · tools 14</sub> | **✗ 45s · 0.95¢**<br><sub>agent 24 · tools 21</sub> |
| account-chores-04 | **✗ 37s · 1.00¢**<br><sub>agent 21 · tools 16</sub> | **✗ 44s · 0.87¢**<br><sub>agent 24 · tools 20</sub> | **✗ 38s · 0.74¢**<br><sub>agent 22 · tools 16</sub> |
| app-qa-01 | 24s · 0.91¢<br><sub>agent 18 · tools 6</sub> | 22s · 0.73¢<br><sub>agent 16 · tools 6</sub> | 21s · 0.60¢<br><sub>agent 15 · tools 6</sub> |
| calendar-02 | 46s · 1.11¢<br><sub>agent 21 · tools 25</sub> | 38s · 0.79¢<br><sub>agent 17 · tools 21</sub> | 29s · 0.99¢<br><sub>agent 21 · tools 8</sub> |
| catalog-to-draft-05 | 68s · 1.49¢<br><sub>agent 38 · tools 30</sub> | **✗ 58s · 1.16¢**<br><sub>agent 28 · tools 30</sub> | 94s · 1.91¢<br><sub>agent 58 · tools 36</sub> |
| collect-rows-03 | 57s · 1.38¢<br><sub>agent 38 · tools 19</sub> | 59s · 1.23¢<br><sub>agent 39 · tools 20</sub> | 49s · 1.11¢<br><sub>agent 34 · tools 15</sub> |
| coursework-03 | 34s · 0.87¢<br><sub>agent 17 · tools 17</sub> | 30s · 1.27¢<br><sub>agent 22 · tools 8</sub> | **✗ 52s · 0.98¢**<br><sub>agent 23 · tools 29</sub> |
| coursework-07 | 36s · 1.01¢<br><sub>agent 24 · tools 12</sub> | 27s · 0.70¢<br><sub>agent 19 · tools 8</sub> | 25s · 0.63¢<br><sub>agent 18 · tools 7</sub> |
| dashboards-02 | **✗ 21s · 0.59¢**<br><sub>agent 9 · tools 12</sub> | **✗ 32s · 0.91¢**<br><sub>agent 21 · tools 11</sub> | **✗ 30s · 0.89¢**<br><sub>agent 19 · tools 11</sub> |
| docs-sheets-05 | 20s · 0.63¢<br><sub>agent 12 · tools 8</sub> | 13s · 0.36¢<br><sub>agent 9 · tools 4</sub> | 13s · 0.39¢<br><sub>agent 8 · tools 5</sub> |
| docs-sheets-06 | 65s · 1.10¢<br><sub>agent 34 · tools 31</sub> | 67s · 2.32¢<br><sub>agent 44 · tools 23</sub> | 54s · 1.15¢<br><sub>agent 30 · tools 24</sub> |
| email-03 | 33s · 1.28¢<br><sub>agent 24 · tools 9</sub> | 41s · 0.80¢<br><sub>agent 18 · tools 23</sub> | 37s · 0.77¢<br><sub>agent 16 · tools 21</sub> |
| email-08 | **✗ 58s · 1.44¢**<br><sub>agent 41 · tools 17</sub> | **✗ 55s · 1.31¢**<br><sub>agent 38 · tools 17</sub> | 48s · 1.14¢<br><sub>agent 37 · tools 11</sub> |
| grocery-cart-03 | 111s · 1.74¢<br><sub>agent 34 · tools 77</sub> | 130s · 1.54¢<br><sub>agent 40 · tools 90</sub> | 81s · 1.98¢<br><sub>agent 37 · tools 44</sub> |
| job-apply-04 | 42s · 1.62¢<br><sub>agent 27 · tools 15</sub> | 39s · 1.37¢<br><sub>agent 25 · tools 14</sub> | 37s · 1.20¢<br><sub>agent 20 · tools 17</sub> |
| job-apply-07 | 36s · 1.15¢<br><sub>agent 24 · tools 12</sub> | 38s · 1.10¢<br><sub>agent 27 · tools 11</sub> | 48s · 1.65¢<br><sub>agent 36 · tools 12</sub> |
| job-apply-08 | 51s · 2.07¢<br><sub>agent 38 · tools 13</sub> | 36s · 1.42¢<br><sub>agent 28 · tools 8</sub> | 46s · 1.50¢<br><sub>agent 36 · tools 10</sub> |
| job-search-06 | 16s · 0.61¢<br><sub>agent 10 · tools 6</sub> | 30s · 1.31¢<br><sub>agent 19 · tools 11</sub> | 35s · 1.26¢<br><sub>agent 21 · tools 14</sub> |
| job-search-12 | 90s · 2.25¢<br><sub>agent 64 · tools 26</sub> | 61s · 1.47¢<br><sub>agent 47 · tools 14</sub> | 97s · 2.55¢<br><sub>agent 69 · tools 28</sub> |
| job-search-13 | 60s · 1.18¢<br><sub>agent 26 · tools 34</sub> | 131s · 2.56¢<br><sub>agent 52 · tools 79</sub> | 65s · 1.31¢<br><sub>agent 27 · tools 38</sub> |
| lead-research-01 | **✗ 42s · 1.70¢**<br><sub>agent 33 · tools 9</sub> | 38s · 1.62¢<br><sub>agent 27 · tools 11</sub> | **✗ 33s · 1.43¢**<br><sub>agent 26 · tools 7</sub> |
| lead-research-09 | 28s · 0.59¢<br><sub>agent 15 · tools 13</sub> | 26s · 0.74¢<br><sub>agent 16 · tools 10</sub> | 28s · 0.70¢<br><sub>agent 15 · tools 13</sub> |
| long-forms-01 | 39s · 1.55¢<br><sub>agent 30 · tools 9</sub> | 40s · 1.26¢<br><sub>agent 34 · tools 6</sub> | 32s · 1.15¢<br><sub>agent 26 · tools 6</sub> |
| maps-places-01 | **✗ 70s · 1.45¢**<br><sub>agent 26 · tools 44</sub> | **✗ 44s · 0.86¢**<br><sub>agent 21 · tools 23</sub> | **✗ 33s · 0.67¢**<br><sub>agent 16 · tools 17</sub> |
| maps-places-02 | 41s · 1.02¢<br><sub>agent 18 · tools 23</sub> | 44s · 0.77¢<br><sub>agent 19 · tools 25</sub> | 39s · 0.74¢<br><sub>agent 18 · tools 21</sub> |
| price-compare-03 | 109s · 9.44¢<br><sub>agent 69 · tools 40</sub> | 118s · 3.20¢<br><sub>agent 52 · tools 66</sub> | 137s · 9.30¢<br><sub>agent 81 · tools 56</sub> |
| price-compare-07 | 117s · 14.36¢<br><sub>agent 76 · tools 41</sub> | **✗ 78s · 3.17¢**<br><sub>agent 50 · tools 28</sub> | 92s · 3.94¢<br><sub>agent 61 · tools 31</sub> |
| research-lookup-01 | 51s · 1.39¢<br><sub>agent 30 · tools 21</sub> | 41s · 0.87¢<br><sub>agent 23 · tools 18</sub> | 39s · 0.83¢<br><sub>agent 22 · tools 17</sub> |
| research-lookup-07 | 10s · 0.38¢<br><sub>agent 6 · tools 4</sub> | 10s · 0.38¢<br><sub>agent 6 · tools 4</sub> | 10s · 0.34¢<br><sub>agent 6 · tools 4</sub> |
| research-lookup-12 | 27s · 0.86¢<br><sub>agent 20 · tools 7</sub> | 28s · 0.79¢<br><sub>agent 21 · tools 7</sub> | 30s · 0.86¢<br><sub>agent 24 · tools 6</sub> |
| shop-filter-04 | 72s · 1.90¢<br><sub>agent 38 · tools 34</sub> | 44s · 1.00¢<br><sub>agent 22 · tools 22</sub> | 45s · 1.62¢<br><sub>agent 29 · tools 16</sub> |
| shop-filter-07 | **✗ 5s · 0.12¢**<br><sub>agent 4 · tools 1</sub> | **✗ 4s · 0.11¢**<br><sub>agent 3 · tools 1</sub> | **✗ 6s · 0.16¢**<br><sub>agent 5 · tools 1</sub> |
| social-read-draft-04 | 45s · 1.66¢<br><sub>agent 26 · tools 19</sub> | 31s · 0.52¢<br><sub>agent 15 · tools 16</sub> | 37s · 0.95¢<br><sub>agent 21 · tools 16</sub> |
| social-read-draft-05 | 49s · 1.34¢<br><sub>agent 34 · tools 15</sub> | 76s · 2.67¢<br><sub>agent 55 · tools 21</sub> | 40s · 1.05¢<br><sub>agent 30 · tools 10</sub> |
| summarize-media-04 | **✗ 92s · 2.91¢**<br><sub>agent 72 · tools 20</sub> | 42s · 1.24¢<br><sub>agent 30 · tools 12</sub> | 56s · 1.90¢<br><sub>agent 45 · tools 11</sub> |
| travel-search-04 | 26s · 0.74¢<br><sub>agent 18 · tools 8</sub> | 18s · 0.55¢<br><sub>agent 13 · tools 5</sub> | 21s · 0.64¢<br><sub>agent 16 · tools 5</sub> |
| travel-search-07 | 79s · 2.94¢<br><sub>agent 45 · tools 34</sub> | **✗ 69s · 2.17¢**<br><sub>agent 40 · tools 29</sub> | **✗ 77s · 3.15¢**<br><sub>agent 50 · tools 27</sub> |
| web-app-records-05 | 56s · 1.29¢<br><sub>agent 25 · tools 31</sub> | 119s · 3.03¢<br><sub>agent 61 · tools 58</sub> | 51s · 1.23¢<br><sub>agent 24 · tools 27</sub> |
| web-app-records-06 | 57s · 1.14¢<br><sub>agent 22 · tools 35</sub> | 53s · 1.33¢<br><sub>agent 22 · tools 31</sub> | 84s · 3.05¢<br><sub>agent 52 · tools 32</sub> |

### Sonnet 5.6

| Task | Run 1 | Run 2 | Run 3 |
| --- | --: | --: | --: |
| account-chores-02 | 60s · 22.19¢<br><sub>agent 40 · tools 20</sub> | 52s · 13.67¢<br><sub>agent 34 · tools 18</sub> | 52s · 12.29¢<br><sub>agent 33 · tools 19</sub> |
| account-chores-04 | 43s · 10.33¢<br><sub>agent 20 · tools 23</sub> | 42s · 8.26¢<br><sub>agent 19 · tools 23</sub> | 53s · 11.04¢<br><sub>agent 24 · tools 29</sub> |
| app-qa-01 | 23s · 14.16¢<br><sub>agent 18 · tools 5</sub> | 27s · 8.73¢<br><sub>agent 22 · tools 5</sub> | 28s · 8.98¢<br><sub>agent 22 · tools 6</sub> |
| calendar-02 | 60s · 16.97¢<br><sub>agent 28 · tools 32</sub> | 68s · 17.48¢<br><sub>agent 30 · tools 38</sub> | 40s · 8.15¢<br><sub>agent 19 · tools 21</sub> |
| catalog-to-draft-05 | 105s · 23.36¢<br><sub>agent 46 · tools 59</sub> | 113s · 23.53¢<br><sub>agent 57 · tools 56</sub> | 105s · 22.46¢<br><sub>agent 43 · tools 62</sub> |
| collect-rows-03 | 74s · 20.12¢<br><sub>agent 41 · tools 33</sub> | 89s · 13.94¢<br><sub>agent 39 · tools 50</sub> | 62s · 11.96¢<br><sub>agent 35 · tools 27</sub> |
| coursework-03 | 44s · 9.44¢<br><sub>agent 16 · tools 28</sub> | 47s · 8.67¢<br><sub>agent 16 · tools 31</sub> | 41s · 9.28¢<br><sub>agent 15 · tools 26</sub> |
| coursework-07 | 45s · 10.74¢<br><sub>agent 23 · tools 22</sub> | 54s · 12.85¢<br><sub>agent 26 · tools 28</sub> | 42s · 11.31¢<br><sub>agent 23 · tools 19</sub> |
| dashboards-02 | 39s · 8.59¢<br><sub>agent 14 · tools 25</sub> | 38s · 8.29¢<br><sub>agent 15 · tools 23</sub> | 40s · 7.72¢<br><sub>agent 15 · tools 25</sub> |
| docs-sheets-05 | 31s · 7.42¢<br><sub>agent 15 · tools 16</sub> | 28s · 6.86¢<br><sub>agent 14 · tools 14</sub> | 30s · 6.86¢<br><sub>agent 14 · tools 16</sub> |
| docs-sheets-06 | 70s · 16.16¢<br><sub>agent 28 · tools 42</sub> | 60s · 14.85¢<br><sub>agent 24 · tools 36</sub> | 69s · 15.50¢<br><sub>agent 26 · tools 43</sub> |
| email-03 | 66s · 11.20¢<br><sub>agent 25 · tools 41</sub> | 68s · 13.73¢<br><sub>agent 24 · tools 44</sub> | 51s · 11.00¢<br><sub>agent 20 · tools 31</sub> |
| email-08 | 65s · 12.38¢<br><sub>agent 31 · tools 34</sub> | 55s · 10.39¢<br><sub>agent 28 · tools 27</sub> | 56s · 10.81¢<br><sub>agent 28 · tools 28</sub> |
| grocery-cart-03 | 150s · 19.10¢<br><sub>agent 36 · tools 114</sub> | 135s · 19.84¢<br><sub>agent 39 · tools 96</sub> | 141s · 17.96¢<br><sub>agent 39 · tools 102</sub> |
| job-apply-04 | 55s · 16.80¢<br><sub>agent 28 · tools 27</sub> | 66s · 20.04¢<br><sub>agent 33 · tools 33</sub> | 55s · 18.45¢<br><sub>agent 28 · tools 27</sub> |
| job-apply-07 | 87s · 19.78¢<br><sub>agent 41 · tools 46</sub> | 88s · 20.85¢<br><sub>agent 55 · tools 33</sub> | 64s · 16.72¢<br><sub>agent 36 · tools 28</sub> |
| job-apply-08 | 57s · 21.61¢<br><sub>agent 37 · tools 20</sub> | 65s · 23.56¢<br><sub>agent 41 · tools 24</sub> | 66s · 24.53¢<br><sub>agent 35 · tools 31</sub> |
| job-search-06 | 49s · 11.00¢<br><sub>agent 20 · tools 29</sub> | 51s · 13.96¢<br><sub>agent 26 · tools 25</sub> | 38s · 10.99¢<br><sub>agent 21 · tools 17</sub> |
| job-search-12 | 61s · 14.87¢<br><sub>agent 36 · tools 25</sub> | 63s · 13.67¢<br><sub>agent 37 · tools 26</sub> | 54s · 13.06¢<br><sub>agent 35 · tools 19</sub> |
| job-search-13 | 89s · 16.41¢<br><sub>agent 30 · tools 59</sub> | 83s · 17.00¢<br><sub>agent 28 · tools 55</sub> | 91s · 15.43¢<br><sub>agent 28 · tools 63</sub> |
| lead-research-01 | 22s · 6.90¢<br><sub>agent 17 · tools 5</sub> | 28s · 6.55¢<br><sub>agent 19 · tools 9</sub> | 25s · 7.73¢<br><sub>agent 20 · tools 5</sub> |
| lead-research-09 | 49s · 8.35¢<br><sub>agent 14 · tools 35</sub> | 49s · 8.35¢<br><sub>agent 17 · tools 32</sub> | 52s · 9.01¢<br><sub>agent 18 · tools 34</sub> |
| long-forms-01 | 27s · 10.04¢<br><sub>agent 19 · tools 8</sub> | 32s · 11.45¢<br><sub>agent 24 · tools 8</sub> | 30s · 11.36¢<br><sub>agent 23 · tools 7</sub> |
| maps-places-01 | 273s · 27.29¢<br><sub>agent 54 · tools 219</sub> | **✗ 133s · 20.68¢**<br><sub>agent 46 · tools 87</sub> | 248s · 28.92¢<br><sub>agent 61 · tools 187</sub> |
| maps-places-02 | 46s · 10.31¢<br><sub>agent 16 · tools 30</sub> | 43s · 8.46¢<br><sub>agent 16 · tools 27</sub> | 42s · 8.63¢<br><sub>agent 16 · tools 26</sub> |
| price-compare-03 | 155s · 38.00¢<br><sub>agent 48 · tools 107</sub> | 171s · 36.90¢<br><sub>agent 54 · tools 117</sub> | 140s · 37.16¢<br><sub>agent 49 · tools 91</sub> |
| price-compare-07 | 187s · 39.46¢<br><sub>agent 61 · tools 126</sub> | 201s · 32.34¢<br><sub>agent 61 · tools 140</sub> | 185s · 33.60¢<br><sub>agent 62 · tools 123</sub> |
| research-lookup-01 | 64s · 16.45¢<br><sub>agent 28 · tools 36</sub> | 69s · 11.94¢<br><sub>agent 23 · tools 46</sub> | 65s · 15.66¢<br><sub>agent 22 · tools 43</sub> |
| research-lookup-07 | 19s · 5.89¢<br><sub>agent 9 · tools 10</sub> | 22s · 7.69¢<br><sub>agent 10 · tools 12</sub> | 22s · 7.48¢<br><sub>agent 11 · tools 11</sub> |
| research-lookup-12 | 18s · 5.27¢<br><sub>agent 12 · tools 6</sub> | 21s · 6.34¢<br><sub>agent 13 · tools 8</sub> | 23s · 6.52¢<br><sub>agent 14 · tools 9</sub> |
| shop-filter-04 | 111s · 24.42¢<br><sub>agent 42 · tools 69</sub> | 88s · 21.37¢<br><sub>agent 38 · tools 50</sub> | 99s · 23.88¢<br><sub>agent 44 · tools 55</sub> |
| shop-filter-07 | **✗ 6s · 1.78¢**<br><sub>agent 5 · tools 1</sub> | **✗ 6s · 1.39¢**<br><sub>agent 5 · tools 1</sub> | **✗ 6s · 1.23¢**<br><sub>agent 5 · tools 1</sub> |
| social-read-draft-04 | 71s · 12.06¢<br><sub>agent 38 · tools 33</sub> | 67s · 9.46¢<br><sub>agent 28 · tools 39</sub> | 88s · 11.85¢<br><sub>agent 38 · tools 50</sub> |
| social-read-draft-05 | 29s · 7.23¢<br><sub>agent 20 · tools 9</sub> | 41s · 7.97¢<br><sub>agent 25 · tools 16</sub> | 35s · 7.24¢<br><sub>agent 26 · tools 9</sub> |
| summarize-media-04 | 58s · 12.53¢<br><sub>agent 34 · tools 24</sub> | 52s · 13.20¢<br><sub>agent 32 · tools 20</sub> | 52s · 11.60¢<br><sub>agent 32 · tools 20</sub> |
| travel-search-04 | 43s · 12.53¢<br><sub>agent 27 · tools 16</sub> | 54s · 14.43¢<br><sub>agent 29 · tools 25</sub> | 42s · 9.82¢<br><sub>agent 22 · tools 20</sub> |
| travel-search-07 | 170s · 31.44¢<br><sub>agent 58 · tools 112</sub> | 120s · 26.32¢<br><sub>agent 36 · tools 84</sub> | 185s · 35.24¢<br><sub>agent 58 · tools 127</sub> |
| web-app-records-05 | 75s · 15.33¢<br><sub>agent 26 · tools 49</sub> | 75s · 15.55¢<br><sub>agent 25 · tools 50</sub> | 73s · 14.29¢<br><sub>agent 24 · tools 49</sub> |
| web-app-records-06 | 61s · 12.03¢<br><sub>agent 22 · tools 39</sub> | 68s · 13.62¢<br><sub>agent 23 · tools 45</sub> | 64s · 11.75¢<br><sub>agent 21 · tools 43</sub> |

### Opus 5.6

| Task | Run 1 | Run 2 | Run 3 |
| --- | --: | --: | --: |
| account-chores-02 | 66s · 41.05¢<br><sub>agent 45 · tools 21</sub> | **✗ 65s · 29.32¢**<br><sub>agent 45 · tools 20</sub> | **✗ 64s · 28.45¢**<br><sub>agent 40 · tools 24</sub> |
| account-chores-04 | 48s · 22.44¢<br><sub>agent 26 · tools 22</sub> | 47s · 21.83¢<br><sub>agent 26 · tools 21</sub> | 55s · 22.71¢<br><sub>agent 31 · tools 24</sub> |
| app-qa-01 | 28s · 28.90¢<br><sub>agent 23 · tools 5</sub> | 26s · 15.59¢<br><sub>agent 21 · tools 5</sub> | 28s · 15.72¢<br><sub>agent 23 · tools 5</sub> |
| calendar-02 | 41s · 16.71¢<br><sub>agent 19 · tools 22</sub> | 59s · 21.00¢<br><sub>agent 22 · tools 37</sub> | 46s · 19.28¢<br><sub>agent 21 · tools 25</sub> |
| catalog-to-draft-05 | 102s · 44.93¢<br><sub>agent 41 · tools 61</sub> | 114s · 42.48¢<br><sub>agent 40 · tools 74</sub> | 111s · 39.28¢<br><sub>agent 39 · tools 72</sub> |
| collect-rows-03 | 51s · 33.02¢<br><sub>agent 34 · tools 17</sub> | 50s · 21.66¢<br><sub>agent 34 · tools 16</sub> | 57s · 22.78¢<br><sub>agent 36 · tools 21</sub> |
| coursework-03 | 45s · 26.60¢<br><sub>agent 18 · tools 27</sub> | 38s · 15.12¢<br><sub>agent 16 · tools 22</sub> | 49s · 19.68¢<br><sub>agent 20 · tools 29</sub> |
| coursework-07 | 38s · 19.20¢<br><sub>agent 20 · tools 18</sub> | 35s · 15.31¢<br><sub>agent 19 · tools 16</sub> | 46s · 19.72¢<br><sub>agent 22 · tools 24</sub> |
| dashboards-02 | 40s · 16.86¢<br><sub>agent 17 · tools 23</sub> | 34s · 16.06¢<br><sub>agent 17 · tools 17</sub> | 33s · 15.98¢<br><sub>agent 16 · tools 17</sub> |
| docs-sheets-05 | 22s · 10.85¢<br><sub>agent 10 · tools 12</sub> | 25s · 10.33¢<br><sub>agent 11 · tools 14</sub> | 18s · 10.83¢<br><sub>agent 10 · tools 8</sub> |
| docs-sheets-06 | 83s · 35.36¢<br><sub>agent 35 · tools 48</sub> | 77s · 32.28¢<br><sub>agent 33 · tools 44</sub> | 78s · 32.95¢<br><sub>agent 34 · tools 44</sub> |
| email-03 | 80s · 28.84¢<br><sub>agent 31 · tools 49</sub> | 70s · 22.72¢<br><sub>agent 24 · tools 46</sub> | 66s · 22.96¢<br><sub>agent 24 · tools 42</sub> |
| email-08 | 55s · 20.13¢<br><sub>agent 29 · tools 26</sub> | 59s · 19.90¢<br><sub>agent 31 · tools 28</sub> | 71s · 24.84¢<br><sub>agent 39 · tools 32</sub> |
| grocery-cart-03 | 153s · 36.18¢<br><sub>agent 51 · tools 102</sub> | 155s · 46.60¢<br><sub>agent 48 · tools 107</sub> | 163s · 40.67¢<br><sub>agent 57 · tools 106</sub> |
| job-apply-04 | 50s · 30.28¢<br><sub>agent 29 · tools 21</sub> | 50s · 28.56¢<br><sub>agent 28 · tools 22</sub> | 47s · 27.63¢<br><sub>agent 28 · tools 19</sub> |
| job-apply-07 | 68s · 31.53¢<br><sub>agent 45 · tools 23</sub> | 56s · 24.84¢<br><sub>agent 31 · tools 25</sub> | 48s · 28.45¢<br><sub>agent 33 · tools 15</sub> |
| job-apply-08 | 65s · 61.45¢<br><sub>agent 46 · tools 19</sub> | 66s · 40.52¢<br><sub>agent 44 · tools 22</sub> | 69s · 47.66¢<br><sub>agent 47 · tools 22</sub> |
| job-search-06 | 45s · 17.66¢<br><sub>agent 26 · tools 19</sub> | 57s · 28.79¢<br><sub>agent 28 · tools 29</sub> | 40s · 23.83¢<br><sub>agent 20 · tools 20</sub> |
| job-search-12 | 52s · 30.66¢<br><sub>agent 32 · tools 20</sub> | 80s · 35.75¢<br><sub>agent 39 · tools 41</sub> | 53s · 23.71¢<br><sub>agent 32 · tools 21</sub> |
| job-search-13 | 126s · 37.83¢<br><sub>agent 48 · tools 78</sub> | 93s · 34.73¢<br><sub>agent 33 · tools 60</sub> | 97s · 37.50¢<br><sub>agent 36 · tools 61</sub> |
| lead-research-01 | 41s · 15.87¢<br><sub>agent 37 · tools 4</sub> | 25s · 12.62¢<br><sub>agent 21 · tools 4</sub> | 27s · 12.36¢<br><sub>agent 19 · tools 8</sub> |
| lead-research-09 | 71s · 16.12¢<br><sub>agent 19 · tools 52</sub> | 63s · 18.26¢<br><sub>agent 16 · tools 47</sub> | 62s · 24.57¢<br><sub>agent 22 · tools 40</sub> |
| long-forms-01 | 44s · 24.84¢<br><sub>agent 28 · tools 16</sub> | 42s · 23.11¢<br><sub>agent 30 · tools 12</sub> | 42s · 22.56¢<br><sub>agent 29 · tools 13</sub> |
| maps-places-01 | 83s · 28.58¢<br><sub>agent 32 · tools 51</sub> | 168s · 49.99¢<br><sub>agent 44 · tools 124</sub> | 85s · 29.34¢<br><sub>agent 28 · tools 57</sub> |
| maps-places-02 | 41s · 18.62¢<br><sub>agent 17 · tools 24</sub> | 52s · 17.94¢<br><sub>agent 19 · tools 33</sub> | 50s · 20.63¢<br><sub>agent 19 · tools 31</sub> |
| price-compare-03 | 137s · 62.50¢<br><sub>agent 46 · tools 91</sub> | 140s · 65.84¢<br><sub>agent 41 · tools 99</sub> | 168s · 74.01¢<br><sub>agent 49 · tools 119</sub> |
| price-compare-07 | 139s · 60.93¢<br><sub>agent 43 · tools 96</sub> | 143s · 60.60¢<br><sub>agent 46 · tools 97</sub> | 104s · 60.73¢<br><sub>agent 40 · tools 64</sub> |
| research-lookup-01 | 60s · 23.33¢<br><sub>agent 23 · tools 37</sub> | 51s · 23.45¢<br><sub>agent 24 · tools 27</sub> | 59s · 26.35¢<br><sub>agent 26 · tools 33</sub> |
| research-lookup-07 | 17s · 13.70¢<br><sub>agent 8 · tools 9</sub> | 18s · 11.82¢<br><sub>agent 9 · tools 9</sub> | 18s · 11.74¢<br><sub>agent 9 · tools 9</sub> |
| research-lookup-12 | 21s · 12.25¢<br><sub>agent 15 · tools 6</sub> | 25s · 11.18¢<br><sub>agent 16 · tools 9</sub> | 26s · 12.48¢<br><sub>agent 16 · tools 10</sub> |
| shop-filter-04 | 106s · 42.96¢<br><sub>agent 41 · tools 65</sub> | 93s · 41.64¢<br><sub>agent 39 · tools 54</sub> | 88s · 38.59¢<br><sub>agent 35 · tools 53</sub> |
| shop-filter-07 | **✗ 5s · 2.95¢**<br><sub>agent 4 · tools 1</sub> | **✗ 6s · 1.74¢**<br><sub>agent 5 · tools 1</sub> | **✗ 6s · 2.92¢**<br><sub>agent 5 · tools 1</sub> |
| social-read-draft-04 | 100s · 19.36¢<br><sub>agent 28 · tools 72</sub> | 81s · 16.75¢<br><sub>agent 26 · tools 55</sub> | 76s · 28.85¢<br><sub>agent 32 · tools 44</sub> |
| social-read-draft-05 | 65s · 32.66¢<br><sub>agent 29 · tools 36</sub> | 81s · 20.48¢<br><sub>agent 24 · tools 57</sub> | 80s · 19.81¢<br><sub>agent 28 · tools 52</sub> |
| summarize-media-04 | 60s · 29.43¢<br><sub>agent 36 · tools 24</sub> | 40s · 21.94¢<br><sub>agent 23 · tools 17</sub> | 48s · 23.30¢<br><sub>agent 24 · tools 24</sub> |
| travel-search-04 | 44s · 17.03¢<br><sub>agent 16 · tools 28</sub> | 45s · 17.06¢<br><sub>agent 20 · tools 25</sub> | 50s · 18.88¢<br><sub>agent 18 · tools 32</sub> |
| travel-search-07 | 147s · 67.14¢<br><sub>agent 47 · tools 100</sub> | 86s · 48.93¢<br><sub>agent 33 · tools 53</sub> | 110s · 43.12¢<br><sub>agent 39 · tools 71</sub> |
| web-app-records-05 | 74s · 30.13¢<br><sub>agent 28 · tools 46</sub> | 80s · 29.09¢<br><sub>agent 27 · tools 53</sub> | 80s · 27.46¢<br><sub>agent 29 · tools 51</sub> |
| web-app-records-06 | 72s · 27.90¢<br><sub>agent 28 · tools 44</sub> | 72s · 24.26¢<br><sub>agent 25 · tools 47</sub> | 69s · 25.18¢<br><sub>agent 27 · tools 42</sub> |
