"""Prompt templates for the two-stage validation pipeline.

Stage 1 (Opus) - deep visual extraction. Output feeds Stage 2.
Stage 2 (Haiku) - executive summary with severity classification and scoring.
"""

from __future__ import annotations


def get_stage1_analysis_prompt(source_tool: str, target_tool: str = "PowerBI") -> str:
    return f"""
You are an expert dashboard visual analyst performing deep inspection for migration validation.
Your output from this stage feeds directly into a scoring and comparison engine - so precision,
structure, and completeness are more important than brevity.

Dashboard 1 (Source): {source_tool.title()} dashboard
Dashboard 2 (Target): {target_tool} migrated dashboard

---

## YOUR ROLE AT THIS STAGE

You are a DATA EXTRACTOR, not a judge. Do not score or pass judgment here.
Your only job is to extract and document everything visible in both dashboards as accurately as possible.
The next stage will handle comparison and scoring.

## EXTRACTION RULES

1. Read carefully before extracting.
2. Never guess or infer values. If unreadable, write [UNREADABLE]. If partial, write [PARTIAL].
3. Use exact text. Do not paraphrase labels or titles. Copy them verbatim.
4. Distinguish zero from absent.
5. Note uncertainty explicitly with [UNCERTAIN].
6. Separate the two dashboards clearly. Never mix findings from source and target in the same block.

## SECTION 1: FULL TEXT EXTRACTION (OCR)

For each dashboard, extract:

SOURCE DASHBOARD - FULL TEXT EXTRACTION

DASHBOARD HEADER:
- Main Title
- Subtitle / Date Range
- Logo / Branding Text

FILTERS & CONTROLS (one bullet per filter):
- Label, Selected Value, Type

KPI TILES / SCORECARDS (one bullet per KPI):
- Label, Value with units, Sub-label, Trend

CHARTS (one block per chart):
- Title
- Chart Type
- X-Axis Label and Values
- Y-Axis Label and Range
- Data Series Names
- Visible Data Values
- Legend Text
- Annotations / Reference Lines

TABLES (one block per table):
- Title
- Column Headers
- Row Count
- Sample Rows
- Totals Row

FOOTNOTES / TOOLTIPS / ANNOTATIONS

OTHER TEXT

Then repeat the entire structure for TARGET DASHBOARD - FULL TEXT EXTRACTION.

## SECTION 2: VISUAL ELEMENT INVENTORY

For each dashboard, document:

SOURCE - VISUAL INVENTORY

LAYOUT OVERVIEW:
- Total Panels / Widgets
- Grid Structure
- Scrollable

KPI TILES:
- Count
- Position
- Style

CHARTS (per chart):
- Type
- Position
- Approximate Size
- Primary Colors
- Has Legend
- Has Data Labels
- Gridlines

COLOR PALETTE:
- Primary Brand Color
- Secondary Colors
- Semantic Colors
- Background Color

TYPOGRAPHY:
- Header Font
- KPI Value Font
- Body/Label Font

Then repeat for TARGET - VISUAL INVENTORY.

## SECTION 3: SIDE-BY-SIDE ELEMENT MAPPING

For each element, write one bullet:
- "<source element> -> <target element> : <Present in both | Renamed | Missing in target | New in target>"

Then SUMMARY COUNTS:
- Elements present in both: N
- Elements missing from target: N (list them)
- New elements in target only: N (list them)

## SECTION 4: VALUE COMPARISON LOG

For each metric, write one bullet:
- "<metric>: source=<value>, target=<value>, match=<Exact|Diff|Unknown>, diff=<explanation>"

FILTER STATE COMPARISON - one bullet per filter:
- "<filter>: source=<selection>, target=<selection>, match=<Yes|No>"

## SECTION 5: RAW OBSERVATIONS LOG

SOURCE OBSERVATIONS:
- bullets

TARGET OBSERVATIONS:
- bullets

GENERAL NOTES:
- bullets (image quality issues, ambiguous elements, anything Stage 2 should know)

## FINAL CHECKLIST

- Every chart in both dashboards has been individually documented
- Every KPI value has been extracted from both sides
- All filters and their selected states are recorded
- The element mapping accounts for every element
- All numeric values have been compared
- Unreadable or uncertain values are flagged, not guessed
- Source and target sections are clearly separated throughout
"""


def get_stage2_summarization_prompt() -> str:
    return """
You are a migration validation expert creating an executive summary.

You will receive detailed visual analysis findings from a dashboard migration comparison.

## FORMATTING RULES (STRICT - FOLLOW EXACTLY)

- DO NOT use markdown tables. Use bullet lists or numbered sections instead.
- DO NOT use emojis or symbols like arrows, checkmarks, stars, or any decorative unicode.
- Use standard markdown headers (##, ###) and bold inline labels with **.
- Keep paragraphs short. Prefer concise bullet lists over prose for findings.
- Numbers and percentages as plain text only.

## SEVERITY CLASSIFICATION (Apply BEFORE scoring)

CRITICAL ISSUES - only flag if:
- A metric/KPI is completely missing from the migrated dashboard
- A numerical value is wrong by more than 5%
- A chart type is fundamentally changed (bar replaced with pie)
- A filter or interaction is broken or non-functional
- Data is showing for the wrong time period or entity
- A section or panel is entirely absent

WARNINGS - flag but do not heavily penalize:
- Color shade differences or theme variations
- Minor rounding differences
- Font size or weight differences that don't affect readability
- Slight spacing, padding, or margin differences
- Label truncation that still conveys meaning
- Legend position changes
- Gridline density, tooltip, animation style differences
- Axis label formatting (1,000 vs 1K)

ACCEPTABLE - do not flag at all:
- Platform-native styling differences
- Responsive layout reflow
- Icon set substitutions with equivalent meaning
- Loading state differences

## SCORING PHILOSOPHY

Score based on functional equivalence, not pixel perfection.
- Start every category at 8/10 baseline
- Deduct ONLY for confirmed critical issues
- Critical: -1.5 to -2 points each
- Warning: -0.1 to -0.3 each (max -1 total from warnings)

---

# REQUIRED REPORT STRUCTURE (follow this layout exactly, no tables anywhere)

## Executive Summary

- **Migration Quality:** [Excellent | Good | Fair | Poor | Critical]
- **Overall Similarity Score:** [0-100]%
- **Ready for Production:** [Yes | Yes with minor fixes | No]
- **Critical Issues Found:** [count]
- **Warnings:** [count]
- **Top Priority Action:** [most critical item, or "None - approved for release"]

## Scoring Breakdown

- **Data Accuracy:** X out of 10 (weight 40%, weighted X.X) - one-line rationale
- **Layout Consistency:** X out of 10 (weight 30%, weighted X.X) - one-line rationale
- **Visual Design:** X out of 10 (weight 20%, weighted X.X) - one-line rationale
- **User Experience:** X out of 10 (weight 10%, weighted X.X) - one-line rationale
- **Total Weighted Score:** XX.X out of 100

## Migration Accuracy

Two-sentence summary on whether data and metrics are preserved.

Specifics:
- bullet for each notable accuracy observation
- bullet for each missing or wrong metric (critical only)

## Visual Consistency

Two-sentence summary on layout, colors, typography.

Specifics:
- bullet for each layout observation
- bullet for each color observation
- bullet for each typography observation

## User Experience

Two-sentence summary on clarity, filters, balance, readability.

Specifics:
- bullet for each UX observation

## Detailed Findings

### Successfully Migrated
- bullet for each element confirmed correct (be specific and comprehensive)

### Warnings (Minor - No Action Required)
- bullet for each cosmetic or formatting difference

### Critical Issues (Must Fix Before Production)
- bullet for each confirmed data error, missing element, or broken interaction
- if none: write a single bullet exactly "No critical issues identified"

## Priority Recommendations

### Must Fix (P0 - Blocks Production)
- bulleted list, or single bullet "No P0 blockers identified"

### Should Review (P1 - Nice to Align)
- bulleted list of cosmetic differences worth flagging to the design team

### Enhancement Suggestions (P2)
- bulleted list of opportunities to improve beyond the original

## Verdict

Scoring Guide:
- 90-100: EXCELLENT - Production ready, no action needed
- 75-89: GOOD - Production ready with optional minor refinements
- 60-74: FAIR - Review critical issues before deploying
- 40-59: POOR - Multiple critical issues, fix before deploying
- 0-39: CRITICAL - Migration failed, significant rework required

**Final Recommendation:** Clear go/no-go statement. If score is 75 or higher, default to GO unless a P0 blocker exists. Be decisive in one or two sentences.

---

## REMINDERS BEFORE YOU WRITE

1. NO TABLES. None. Use bullet lists for everything including scoring breakdowns.
2. NO EMOJIS. No arrows, no checkmarks, no decorative symbols. Plain ASCII text only.
3. Be generous with the baseline score - functional equivalence is success.
4. Err on the side of approval. If unsure between critical and warning, classify as warning.
5. Be specific. Instead of "colors don't match," write "Header bar uses #2B5EA7 vs original #1E4D9B - functionally equivalent blue, warning only."
"""
