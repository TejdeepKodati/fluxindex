# DESIGN.md - FluxIndex

## Visual Concept
Precision Daylight Blueprint: a light-mode technical search workbench modeled after Swiss index catalogs and search diagnostic consoles. Clean 1px hairline rules separate query controls, personalization weights, ranked results, and live index-delta telemetry without nested SaaS-card clutter.

## Color Palette
- `--bg-canvas`: `#F7F9FC` (Cool Alabaster page ground)
- `--bg-surface`: `#FFFFFF` (Primary workbench and slide-over drawer)
- `--bg-inset`: `#EEF2F7` (Filter rail and vector/score inset)
- `--text-primary`: `#0F172A` (Deep Slate body and headings)
- `--text-muted`: `#475569` (Muted slate secondary metadata)
- `--border`: `#CBD5E1` (1px hairline dividers and input strokes)
- `--primary`: `#1D4ED8` (Cobalt Blue primary actions and active retrieval mode)
- `--success`: `#0F766E` (Deep Teal semantic-match highlights and live upsert pass)
- `--warning`: `#B45309` (Amber freshness decay and churn delta indicators)
- `--danger`: `#BE123C` (Crimson tombstone deletes and hard-constraint exclusions)

## Typography
- Display and UI: `Plus Jakarta Sans` (weights 400, 500, 600, 700; tight `-0.02em` tracking on headings)
- Telemetry and Numeric Metrics: `IBM Plex Mono` (tabular numerals for RRF scores, cosine similarity, BM25 rank, p95 latency, and index generation counters)

## Layout and Navigation Model
- Sticky 52px top utility bar (`#FFFFFF` solid background with `1px solid #CBD5E1` bottom border, `scroll-padding-top: 64px` on root): brand title on left, live index generation/count readout in center, and the credit link `made with \u2665 by Tejdeep` (rendered with heart glyph) at the top right linking directly to `https://github.com/TejdeepKodati/fluxindex`.
- Prominent command search bar directly below the top bar with a segmented retrieval-mode switch (`Hybrid RRF`, `Dense Semantic`, `BM25 Lexical`), MMR diversity toggle, and `Mutate Index` trigger.
- Desktop two-column split: left `280px` Constraint and Personalization Rail (skills profile, work-mode constraint, excluded tags, fusion/personalization sliders; collapses into an accessible filter drawer on mobile `<900px`) beside the main hairline-divided ranked result stream.
- Selecting any ranked result opens a responsive Score Breakdown & Index Telemetry side panel (or modal drawer on narrow viewports) showing exact per-factor contributions and live upsert/expire controls.

## Why It Fits
Search engineers and active explorers scanning ranked items require crisp daylight contrast, compact hairline rows rather than chunky cards, tabular numeric alignment, and direct side-by-side inspection of how retrieval weights and live index mutations alter rankings.

## Accessibility and Responsiveness Principles
- High-contrast text (`>=4.5:1`), visible `2px solid #1D4ED8` focus rings with `2px` offset, keyboard-navigable drawers and toggles, `prefers-reduced-motion` support, and clean reflow down to `375px` mobile width with zero horizontal overflow or header occlusion.
