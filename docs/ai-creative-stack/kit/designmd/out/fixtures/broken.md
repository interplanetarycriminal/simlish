---
version: alpha
name: Harbour (broken)
colors:
  primary: "#1D6A84"
  primary-alt: "#1E6B85"
  on-primary: "#FFFFFF"
  caution: "#777777"
  ink: #17201E
  neutral: "#F2F4F1"
  loop-a: "{colors.loop-b}"
  loop-b: "{colors.loop-a}"
colours:
  brand: "#FF0000"
typography:
  h1: { fontFamily: "Fraunces, serif", fontSize: 2.25rem, fontWeight: 700 }
  h2: { fontFamily: "Fraunces, serif", fontSize: 1.75rem, fontWeight: 600 }
  h3: { fontFamily: "Fraunces, serif", fontSize: 2rem, fontWeight: 600 }
  body-md: { fontFamily: "Inter, sans-serif", fontSize: 1rem, fontWeight: 400, lineHeight: 1.5 }
rounded:
  sm: 4px
  md: 8px
spacing:
  xs: 4px
  sm: 8px
  md: 16px
  lg: 24px
  xl: 32px
  odd: 13px
motion:
  quick:
    duration: fast
    timingFunction: ease-out
  slow:
    duration: 2500ms
    timingFunction: ease-in-out
components:
  button-primary:
    backgroundColor: "{colors.primary}"
    textColor: "{colors.on-primary}"
    padding: 8px 16px
  button-caution:
    backgroundColor: "{colors.caution}"
    textColor: "{colors.on-primary}"
  button-secondary:
    backgroundColor: "{colors.brand-blue}"
    textColor: "{colors.on-primary}"
  card:
    backgroundColor: "{colors.neutral}"
    textColor: "{colors.ink}"
materials:
  primary:
    roughness: 1.4
---

## Overview

A copy of Harbour with problems planted for the linter.

## Colors

Teal, a caution grey and an ink that YAML swallowed.

## Shapes

Small radii.

## Motion & Micro-interaction

Quick and slow transitions.

## Components

Buttons and a card.

## Layout

A spacing scale with one stray value.
