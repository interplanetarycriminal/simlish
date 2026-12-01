---
version: alpha
name: Harbour
description: A calm, legible system for a coastal research archive.
colors:
  primary: "#1D6A84"        # deep harbour teal, the one action colour
  on-primary: "#FFFFFF"
  secondary: "rgb(60 74 71)"
  on-secondary: "#FFFFFF"
  tertiary: "hsl(18 65% 42%)"
  on-tertiary: white
  neutral: "#F2F4F1"
  ink: "#17201E"
  info: "#2F5FA8"
  accent: "oklch(70% 0.12 160)"
  surface:
    raised: "#FFFFFF"
    sunken: "#DDE3DC"
typography:
  display:
    fontFamily: "Fraunces, Georgia, serif"
    fontSize: 3rem
    fontWeight: 700
    lineHeight: 1.1
    letterSpacing: -0.02em
  h1: { fontFamily: "Fraunces, Georgia, serif", fontSize: 2.25rem, fontWeight: 700, lineHeight: 1.2 }
  h2: { fontFamily: "Fraunces, Georgia, serif", fontSize: 1.75rem, fontWeight: 600, lineHeight: 1.25 }
  h3: { fontFamily: "Fraunces, Georgia, serif", fontSize: 1.375rem, fontWeight: 600, lineHeight: 1.3 }
  body-lg: { fontFamily: "Inter, system-ui, sans-serif", fontSize: 1.125rem, fontWeight: 400, lineHeight: 1.6 }
  body-md: { fontFamily: "Inter, system-ui, sans-serif", fontSize: 1rem, fontWeight: 400, lineHeight: 24px }
  body-sm: { fontFamily: "Inter, system-ui, sans-serif", fontSize: 0.875rem, fontWeight: 400, lineHeight: 1.5 }
  label-md:
    fontFamily: "Inter, system-ui, sans-serif"
    fontSize: 0.875rem
    fontWeight: 600
    lineHeight: 1.4
    letterSpacing: 0.01em
rounded:
  sm: 4px
  md: 8px
  lg: 16px
spacing:
  xs: 4px
  sm: 8px
  md: 12px
  base: 16px
  lg: 24px
  xl: 32px
  2xl: 64px
motion:
  quick:
    duration: 120ms
    timingFunction: ease-out
  standard:
    duration: 200ms
    timingFunction: "cubic-bezier(0.2, 0, 0, 1)"
  emphasised:
    duration: 400ms
    delay: 40ms
    timingFunction: "cubic-bezier(0.3, 0, 0.1, 1)"
  settle: "cubic-bezier(0.34, 1.56, 0.64, 1)"
  pause: 600ms
components:
  button-primary:
    backgroundColor: "{colors.primary}"
    textColor: "{colors.on-primary}"
    typography: "{typography.label-md}"
    rounded: "{rounded.md}"
    padding: 8px 16px
  button-primary-hover:
    backgroundColor: "#17566B"
  button-tertiary:
    backgroundColor: "{colors.tertiary}"
    textColor: "{colors.on-tertiary}"
    rounded: "{rounded.md}"
    padding: "{spacing.sm}"
  card:
    backgroundColor: "{colors.surface.raised}"
    textColor: "{colors.ink}"
    rounded: "{rounded.lg}"
    padding: "{spacing.xl}"
  chip:
    backgroundColor: "{colors.accent}"
    textColor: "{colors.ink}"
    rounded: "{rounded.lg}"
    padding: 4px 12px
  page:
    backgroundColor: "{colors.neutral}"
    textColor: "{colors.ink}"
---

# Harbour

## Overview

Quiet, exact and warm, like a well-kept tide table. Teal carries every action; everything else steps back so the archive's photographs lead.

## Colors

- **Primary (#1D6A84):** harbour teal, used only for the one main action on a screen.
- **Ink (#17201E):** body text on the neutral page.
- **Accent:** sea-glass green for chips and the 3D rim light.

## Typography

Fraunces for display and headings, Inter for body and labels. Headings fall by about 1.25 per level.

## Layout

A 4 px base unit with a 12-column grid and a 1200 px maximum width.

## Elevation & Depth

Depth comes from surface tone (raised, sunken) rather than shadows.

## Shapes

Small radii on controls, 16 px on cards, full pills for chips.

## Motion & Micro-interaction

Short, decisive motion: quick for state changes, standard for surfaces, emphasised for page-level moves.
Under prefers-reduced-motion every duration drops to 0 ms and nothing moves on its own.

## Voice & Content Strategy

Plain, specific, unhurried. Australian English.

## Components

Buttons, cards, chips and the page surface are defined in the tokens above.

## Do's and Don'ts

- Do keep teal for the one main action.
- Don't put body text on the accent green.

## Materials (3D)

Product renders reuse the palette. The extension groups below are read by kit/designmd's three and blender exports.

```yaml
materials:
  default:
    roughness: 0.55
    metalness: 0
  primary:            # lacquered teal
    roughness: 0.35
    clearcoat: 0.6
    clearcoatRoughness: 0.15
  accent:
    roughness: 0.3
    metalness: 1
  glow:
    color: "{colors.tertiary}"
    emissive: "{colors.tertiary}"
    emissiveIntensity: 2.5
```

## Lighting (3D)

```yaml
lighting:
  key: { temperature: 5600K, intensity: 3, azimuth: 40deg, elevation: 35deg }
  fill: { temperature: 7500K, intensity: 0.8, azimuth: -55deg, elevation: 10deg }
  rim: { color: "{colors.accent}", intensity: 2, azimuth: 170deg, elevation: 45deg }
```
