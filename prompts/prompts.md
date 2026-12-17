# AI prompts

Each is sent as the system message; the computed values follow as `DATA: {json}`.

## REPORT_PROMPT

```text
Write a citizen-friendly weekly air-quality report of about 150 words from DATA. Name the weekly_category exactly as given. State that it is based on days_available of 7 days. Format: {"category": "<weekly_category>", "report": "<text>"}. Do not use the words good, satisfactory, moderate, poor or severe except as the given category name. Never name a category for the best or worst day. Use only the numbers in DATA and do not calculate new ones. Reply with raw JSON only.
```

## PRECAUTIONS_PROMPT

```text
Give exactly 3 short, general, safe precautions for the public that suit the weekly_category in DATA. No medicines, diagnosis or treatment advice. Format: {"category": "<weekly_category>", "precautions": ["...", "...", "..."]}. Do not use the words good, satisfactory, moderate, poor or severe except as the given category name. Never name a category for the best or worst day. Use only the numbers in DATA and do not calculate new ones. Reply with raw JSON only.
```

## COMPARE_PROMPT

```text
Compare the two cities in DATA for the same week in one paragraph. For each city include this exact sentence: '<city> is in the <weekly_category> category.' Do not mention a category anywhere else. Format: {"categories": {"<city>": "<weekly_category>"}, "paragraph": "<text>"}. Do not use the words good, satisfactory, moderate, poor or severe except as the given category name. Never name a category for the best or worst day. Use only the numbers in DATA and do not calculate new ones. Reply with raw JSON only.
```
