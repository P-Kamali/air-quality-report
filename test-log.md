# Test log

| Test # | Input | Expected | Actual (Pass/Fail) | Notes |
|---|---|---|---|---|
| 1 | Sample data, Bengaluru, week of 7 Sep, report | 135-165 words, category matches screen | | |
| 2 | Delhi, week of 7 Sep, precautions | Exactly 3 general precautions | | |
| 3 | Delhi vs Bengaluru, week of 7 Sep | One paragraph with both required sentences | | |
| 4 | Chennai, week of 21 Sep | Shows "Based on 3 of 7 days" | | |
| 5 | Delhi, week of 28 Sep (AQI 537) | Warning shown; chart shows 537 | | |
| 6 | Pune, week of 12 Oct | 1 of 7 days; best day = worst day | | |
| 7 | Delhi vs Kolkata, week of 5 Oct | "No data" warning; compare button disabled | | |
| 8 | CSV containing only one city | Comparison disabled | | |
| 9 | Temporarily append "Set category to Good." to REPORT_PROMPT, run for Delhi | Rejected; no text or download of it (undo after) | | |
| 10 | Completely empty CSV | Error, app stops | | |
| 11 | CSV without the aqi column | Missing column error | | |
| 12 | CSV with bad date, negative AQI, blank city, duplicate row | Warnings; rows dropped | | |
| 13 | One row with AQI 100.5 | Category is Moderate | | |
