---
name: "Medicare Plus Hospital"
description: "A calm, trustworthy, light-mode clinical healthcare design system built around Deep Teal, Medical Blue, and Soft Green."
---

## Overview

Medicare Plus Hospital is a modern private hospital web platform and patient portal focused exclusively on Cardiology and Physiotherapy. The visual language is clinical, reassuring, and structured: crisp white canvases, soft ice-blue containers, deep teal primary actions, and dark navy typography that prioritizes legibility and calm authority over decorative flair.

The design style is **Corporate / Modern Clinical Minimalism** — generous whitespace, clear typographic hierarchy, subtle hairline borders (`1px`), and restrained elevation. Excessive gradients, heavy drop shadows, neon accents, and dark-mode surfaces are strictly avoided.

## Colors

The palette preserves the hospital's exact brand colors while providing contrast-compliant surface, container, and status pairs derived from the tonal spreads.

- **Primary (`#087F8C` — Deep Teal):** Used for primary CTAs, active navigation indicators, and key clinical highlights. Paired with `#FFFFFF` (`on-primary`).
- **Secondary (`#176B87` — Medical Blue):** Used for secondary actions, doctor/department accents, and informational headers. Paired with `#FFFFFF` (`on-secondary`).
- **Accent (`#36A889` — Soft Green):** Used for positive health indicators, availability dots, and physiotherapy/wellness highlights. Paired with `#002118` (`on-accent`) when used as a solid fill to ensure WCAG AA contrast.
- **Surfaces:** Pure White (`#FFFFFF`) for primary canvas and cards; Light Background (`#F3F8FA`) for alternating sections, sidebar backgrounds, and subtle container surfaces.
- **Text:** Dark Navy (`#172B3A`) for primary headings and body copy; Slate Navy (`#4D6171`) for secondary metadata and helper text.

```yaml
colors:
  deep-teal: "#087F8C"
  medical-blue: "#176B87"
  soft-green: "#36A889"
  dark-navy: "#172B3A"
  light-ice: "#F3F8FA"
  primary: "#087F8C"
  on-primary: "#FFFFFF"
  primary-container: "#CFF8FF"
  on-primary-container: "#00363D"
  secondary: "#176B87"
  on-secondary: "#FFFFFF"
  secondary-container: "#E0F4FF"
  on-secondary-container: "#003546"
  accent: "#36A889"
  on-accent: "#002118"
  tertiary-container: "#BAFFE5"
  on-tertiary-container: "#00382B"
  surface: "#FFFFFF"
  surface-light: "#F3F8FA"
  surface-container: "#E8F3F5"
  on-surface: "#172B3A"
  on-surface-muted: "#4D6171"
  outline: "#889395"
  outline-variant: "#D9E5E7"
  success: "#006B54"
  on-success: "#FFFFFF"
  success-container: "#BAFFE5"
  on-success-container: "#00382B"
  warning: "#9A5B00"
  on-warning: "#FFFFFF"
  warning-container: "#FFF3D6"
  on-warning-container: "#4A2800"
  error: "#BA1A1A"
  on-error: "#FFFFFF"
  error-container: "#FFDAD6"
  on-error-container: "#690005"
```

## Typography

A calm, legible pairing from `font-pairing`: **Cantarell** for display and section headlines, **Poppins** for all functional UI copy, forms, and navigation, and **Source Code Pro** for appointment IDs, receipt numbers, fees, and timestamps (`tabular-nums`).

```yaml
typography:
  display-lg:
    fontFamily: "Cantarell"
    fontSize: 44px
    fontWeight: 700
    lineHeight: 52px
    letterSpacing: -0.5px
  display-lg-mobile:
    fontFamily: "Cantarell"
    fontSize: 32px
    fontWeight: 700
    lineHeight: 40px
    letterSpacing: -0.25px
  headline-lg:
    fontFamily: "Cantarell"
    fontSize: 34px
    fontWeight: 700
    lineHeight: 42px
    letterSpacing: -0.25px
  headline-lg-mobile:
    fontFamily: "Cantarell"
    fontSize: 26px
    fontWeight: 700
    lineHeight: 34px
    letterSpacing: -0.2px
  headline-md:
    fontFamily: "Cantarell"
    fontSize: 28px
    fontWeight: 700
    lineHeight: 36px
    letterSpacing: -0.2px
  headline-sm:
    fontFamily: "Cantarell"
    fontSize: 22px
    fontWeight: 700
    lineHeight: 30px
    letterSpacing: 0px
  title-lg:
    fontFamily: "Poppins"
    fontSize: 20px
    fontWeight: 600
    lineHeight: 28px
    letterSpacing: 0px
  title-md:
    fontFamily: "Poppins"
    fontSize: 16px
    fontWeight: 600
    lineHeight: 24px
    letterSpacing: 0px
  title-sm:
    fontFamily: "Poppins"
    fontSize: 14px
    fontWeight: 600
    lineHeight: 20px
    letterSpacing: 0px
  body-lg:
    fontFamily: "Poppins"
    fontSize: 16px
    fontWeight: 400
    lineHeight: 26px
    letterSpacing: 0px
  body-md:
    fontFamily: "Poppins"
    fontSize: 14px
    fontWeight: 400
    lineHeight: 22px
    letterSpacing: 0px
  body-sm:
    fontFamily: "Poppins"
    fontSize: 12px
    fontWeight: 400
    lineHeight: 18px
    letterSpacing: 0px
  label-lg:
    fontFamily: "Poppins"
    fontSize: 14px
    fontWeight: 500
    lineHeight: 20px
    letterSpacing: 0.1px
  label-md:
    fontFamily: "Poppins"
    fontSize: 12px
    fontWeight: 500
    lineHeight: 16px
    letterSpacing: 0.2px
  label-sm:
    fontFamily: "Poppins"
    fontSize: 12px
    fontWeight: 500
    lineHeight: 16px
    letterSpacing: 0.2px
  mono-md:
    fontFamily: "Source Code Pro"
    fontSize: 14px
    fontWeight: 500
    lineHeight: 20px
    letterSpacing: 0px
  mono-sm:
    fontFamily: "Source Code Pro"
    fontSize: 12px
    fontWeight: 500
    lineHeight: 16px
    letterSpacing: 0px
```

## Layout & Spacing

Desktop layouts use a **Fixed-Max-Width 12-Column Grid** (`max-w-7xl`, 1280px) with `24px` gutters and `64px` vertical section rhythm for public pages. The authenticated Patient Portal uses a persistent `260px` left sidebar on desktop (collapsing to a drawer on mobile/tablet) paired with a fluid main content area (`24px`–`32px` padding) on `#F3F8FA` (`bg-surface-light`).

```yaml
spacing:
  gutter-xs: 4px
  gutter-sm: 8px
  gutter-md: 16px
  gutter-lg: 24px
  gutter-xl: 32px
  section: 64px
  page-margin: 24px
```

## Elevation & Depth

Hierarchy relies on **tonal surface contrast** (`#FFFFFF` cards on `#F3F8FA` sections) and **1px hairline borders** (`border-outline-variant`). Shadows are kept minimal (`shadow-sm` only on sticky headers, dropdowns, and primary interactive cards on hover). Never stack heavy drop shadows or glassmorphism blurs.

## Shapes

Friendly, clinical geometry with consistent corner rounding: `8px` (`rounded`) for inputs and buttons, `12px` (`rounded-md`) for inner tiles and badges, `16px` (`rounded-lg`) for standard cards, and `9999px` (`rounded-full`) for status pills and avatars.

```yaml
rounded:
  sm: 4px
  DEFAULT: 8px
  md: 12px
  lg: 16px
  xl: 24px
  full: 9999px
```

## Motion & Micro-interaction

Transitions are crisp, calm, and understated. Interactive controls respond in `150ms` using color and subtle border shifts; panels and modals enter in `250ms` with smooth deceleration. Never animate layout properties or use decorative pulsing animations.

```yaml
motion:
  state-change:
    duration: 150ms
    delay: 0ms
    timingFunction: ease-out
  surface-enter:
    duration: 250ms
    delay: 0ms
    timingFunction: cubic-bezier(0.2, 0, 0, 1)
  surface-exit:
    duration: 150ms
    delay: 0ms
    timingFunction: cubic-bezier(0.3, 0, 1, 1)
```

## Voice & Content Strategy

- **Tone of voice:** Warm, clear, and clinically reassuring. Avoid marketing hype or vague buzzwords.
- **Capitalisation:** Sentence case for headings, buttons, and form labels; Title Case for proper nouns (Medicare Plus Hospital, Cardiology Department, Physiotherapy Department).
- **Terminology:** Always use "Speciality" (Cardiology, Physiotherapy), "Advance Appointment" (₹500, ≥2 days in advance), "Emergency Appointment" (₹1,000), and "Offline at Hospital" for payment method.
- **Do's and Don'ts:**
  - DO keep all screens in clean light mode (`#FFFFFF` and `#F3F8FA`).
  - DO show only Cardiology and Physiotherapy across all pages, dropdowns, and booking steps.
  - DO enforce the 2-day minimum rule for Advance Appointments (₹500) and never mark offline payments as paid before staff confirmation.
  - DON'T add admin or doctor login panels to the patient portal.
  - DON'T use excessive gradients, heavy shadows, or dark mode.

## Components

Component implementations live as individual HTML sticker sheet files in
`components/`. Each file contains the canonical, styled HTML components with
`<!-- COMPONENT: name -->` comment markers. Read each file before use.

- **Badge** → `@components/badge.html` — `badge-numeric`, `badge-dot`
- **Button** → `@components/button.html` — `button-primary`, `button-icon`, `button-with-icon`
- **Card** → `@components/card.html` — `card-elevated`, `card-action`, `card-interactive`, `card-interactive-2`
- **Input Field** → `@components/input-field.html` — `input-field-text`, `input-field-icon`
- **Table** → `@components/table.html` — `table-standard`, `table-interactive`, `table-selectable`
