---
version: "alpha"
name: "Round trip"
description: "Built by kit/designmd from out/roundtrip/tokens.json; review before adopting."
colors:
  brand:
    brand-1: "#2363cf"
    brand-2: "#bf315c"
  neutral:
    neutral-1: "#152137"
    neutral-2: "#fbfcff"
    neutral-3: "#d0d9e7"
  primary: "{colors.brand.brand-1}"
  background: "{colors.neutral.neutral-2}"
  on-background: "{colors.neutral.neutral-1}"
  on-primary: "{colors.neutral.neutral-2}"
typography:
  text-1:
    fontFamily: "Verdana, sans-serif"
    fontSize: 16px
    fontWeight: 400
    lineHeight: 1.5
    letterSpacing: 0px
  text-2:
    fontFamily: "Georgia, serif"
    fontSize: 32px
    fontWeight: 700
    lineHeight: 1.25
    letterSpacing: 0px
rounded:
  radius-1: 4px
  radius-2: 8px
spacing:
  space-1: 4px
  space-2: 8px
  space-3: 16px
  space-4: 24px
motion:
  duration-1: 200ms
  easing-1: "cubic-bezier(0, 0, 0.58, 1)"
  transition-1:
    duration: 200ms
    timingFunction: "cubic-bezier(0, 0, 0.58, 1)"
components:
  button-primary:
    backgroundColor: "{colors.primary}"
    textColor: "{colors.on-primary}"
    rounded: "{rounded.radius-1}"
  page:
    backgroundColor: "{colors.background}"
    textColor: "{colors.on-background}"
---

## Overview

Draft built by kit/designmd from `out/roundtrip/tokens.json`. The values are measured, the intent is not: a person must write the identity, voice and rules below before this file becomes the authority.

## Colors

- `brand.brand-1`: #2363cf (background 3)
- `brand.brand-2`: #bf315c (text 2)
- `neutral.neutral-1`: #152137 (text 12)
- `neutral.neutral-2`: #fbfcff (background 4)
- `neutral.neutral-3`: #d0d9e7 (border 4)

## Typography

- `text-1`: 16px / 1.5 at 400
- `text-2`: 32px / 1.25 at 700

## Layout

Base unit 4px (100% of spacing values are multiples).
Breakpoints: 768px.

## Elevation & Depth

- `shadow-1`: `rgba(21, 33, 55, 0.12) 0px 1px 2px 0px`

## Shapes

Corner radii: 4px, 8px.

## Motion & Micro-interaction

Durations and easings as tokenised above. Under prefers-reduced-motion, durations drop to 0 ms (the CSS export does this) and nothing moves on its own.

## Voice & Content Strategy

_To fill in._

## Components

- `button-primary`
- `page`

## Do's and Don'ts

_To fill in._
