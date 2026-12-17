# City Air Quality Report Generator

## Problem and Dataset Source
Daily air-quality readings are hard for citizens to interpret. This app turns them into a weekly report.
Dataset: synthetic data made by `generate_data.py` (seed 42). It is not real measurement data.

## AI Workflow and Prompts
1. pandas cleans the data and computes all statistics and categories.
2. Only the computed values are sent to Groq.
3. The JSON reply is parsed and checked (category, category words, word count, structure).
4. Only accepted text is shown and downloadable.

Prompts: [prompts/prompts.md](prompts/prompts.md)

## Model Used
openai/gpt-oss-20b via Groq API

## Test Results
See [test-log.md](test-log.md). Passed: ___ / 13

## Improvement and Re-test
Change tried: ___
Before (accepted out of 10): ___
After (accepted out of 10): ___
Did it help? ___

## Responsible AI Checks
- Statistics and categories come from code; mismatched AI categories are rejected.
- Precautions are general, not medical advice.
- Data source and date range are added to the download by Python.
- No personal or confidential data; API key is never committed.
- Limit: automated checks cannot verify every claim, so review AI text before use.

## Live App Link
https://air-quality-report-nzagkesphhbyj3s8dujczn.streamlit.app
___
