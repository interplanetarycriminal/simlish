---
version: "alpha"
name: "Chain"
description: "Built by kit/designmd from out/chain/extract/tokens.json; review before adopting."
colors:
  brand:
    brand-1: "#2363cf"
  neutral:
    neutral-1: "#d0d9e7"
    neutral-2: "#ffffff"
    neutral-3: "#152137"
    neutral-4: "#fbfcff"
  primary: "{colors.brand.brand-1}"
  background: "{colors.neutral.neutral-2}"
  on-background: "{colors.neutral.neutral-3}"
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
  space-1: 8px
  space-2: 16px
  space-3: 24px
  space-4: 32px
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

Draft built by kit/designmd from `out/chain/extract/tokens.json`. The values are measured, the intent is not: a person must write the identity, voice and rules below before this file becomes the authority.

## Colors

- `brand.brand-1`: #2363cf (background 2)
- `neutral.neutral-1`: #d0d9e7 (border 8)
- `neutral.neutral-2`: #ffffff (background 2, text 2)
- `neutral.neutral-3`: #152137 (text 3)
- `neutral.neutral-4`: #fbfcff (background 1)

## Typography

- `text-1`: 16px / 1.5 at 400
- `text-2`: 32px / 1.25 at 700

## Layout

Base unit 8px (100% of spacing values are multiples).
No breakpoints recorded.

## Elevation & Depth

_No shadows recorded._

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
