---
name: Archive Lens
colors:
  surface: '#f8f9fa'
  surface-dim: '#d9dadb'
  surface-bright: '#f8f9fa'
  surface-container-lowest: '#ffffff'
  surface-container-low: '#f3f4f5'
  surface-container: '#edeeef'
  surface-container-high: '#e7e8e9'
  surface-container-highest: '#e1e3e4'
  on-surface: '#191c1d'
  on-surface-variant: '#414754'
  inverse-surface: '#2e3132'
  inverse-on-surface: '#f0f1f2'
  outline: '#727785'
  outline-variant: '#c1c6d6'
  surface-tint: '#005bc0'
  primary: '#005bbf'
  on-primary: '#ffffff'
  primary-container: '#1a73e8'
  on-primary-container: '#ffffff'
  inverse-primary: '#adc7ff'
  secondary: '#315f9d'
  on-secondary: '#ffffff'
  secondary-container: '#90bafe'
  on-secondary-container: '#154986'
  tertiary: '#4f5f74'
  on-tertiary: '#ffffff'
  tertiary-container: '#68788e'
  on-tertiary-container: '#ffffff'
  error: '#ba1a1a'
  on-error: '#ffffff'
  error-container: '#ffdad6'
  on-error-container: '#93000a'
  primary-fixed: '#d8e2ff'
  primary-fixed-dim: '#adc7ff'
  on-primary-fixed: '#001a41'
  on-primary-fixed-variant: '#004493'
  secondary-fixed: '#d5e3ff'
  secondary-fixed-dim: '#a8c8ff'
  on-secondary-fixed: '#001b3c'
  on-secondary-fixed-variant: '#114784'
  tertiary-fixed: '#d3e4fd'
  tertiary-fixed-dim: '#b7c8e0'
  on-tertiary-fixed: '#0b1d2f'
  on-tertiary-fixed-variant: '#38485c'
  background: '#f8f9fa'
  on-background: '#191c1d'
  surface-variant: '#e1e3e4'
typography:
  display-lg:
    fontFamily: Inter
    fontSize: 44px
    fontWeight: '700'
    lineHeight: 52px
    letterSpacing: -0.02em
  headline-lg:
    fontFamily: Inter
    fontSize: 32px
    fontWeight: '600'
    lineHeight: 40px
    letterSpacing: -0.01em
  headline-lg-mobile:
    fontFamily: Inter
    fontSize: 24px
    fontWeight: '600'
    lineHeight: 32px
  title-md:
    fontFamily: Inter
    fontSize: 18px
    fontWeight: '600'
    lineHeight: 24px
  body-lg:
    fontFamily: Inter
    fontSize: 16px
    fontWeight: '400'
    lineHeight: 24px
  body-sm:
    fontFamily: Inter
    fontSize: 14px
    fontWeight: '400'
    lineHeight: 20px
  label-md:
    fontFamily: Inter
    fontSize: 12px
    fontWeight: '500'
    lineHeight: 16px
    letterSpacing: 0.05em
  code-sm:
    fontFamily: jetbrainsMono
    fontSize: 13px
    fontWeight: '400'
    lineHeight: 18px
rounded:
  sm: 0.25rem
  DEFAULT: 0.5rem
  md: 0.75rem
  lg: 1rem
  xl: 1.5rem
  full: 9999px
spacing:
  unit: 4px
  xs: 4px
  sm: 8px
  md: 16px
  lg: 24px
  xl: 32px
  container-max: 1280px
  gutter: 16px
---

## Brand & Style
The design system for this multimodal search tool is built on a foundation of **Sophisticated Modernism**. It targets power users who require a high-performance, tech-forward interface that feels both futuristic and dependable. The aesthetic draws heavy inspiration from high-end AI platforms, utilizing a mix of **Minimalism** and subtle **Glassmorphism** to create a "native Android" sensation within a web environment.

The emotional response should be one of "effortless intelligence." The UI recedes to prioritize content, using vibrant accents only to denote AI-driven actions or active states. The interface feels light, airy, and precise, mirroring the speed and clarity of the search results it delivers.

## Colors
The palette is rooted in a deep, authoritative **Navy** used for core structural elements and dark-mode surfaces. The primary interaction color is a vibrant **Google-inspired Blue**, supported by a spectrum of purples and lighter blues used in gradients to signify "intelligence" or "multimodal processing."

- **Primary:** Deep Blue (#1A73E8) for primary actions and brand presence.
- **Surface:** Clean White (#FFFFFF) or Light Gray (#F8F9FA) for high legibility.
- **Accent:** A signature Gemini-style gradient for AI response headers and search triggers.
- **Semantic:** Clear distinctions for success (green), error (red), and warning (amber) using desaturated tones to maintain the professional aesthetic.

## Typography
This design system utilizes **Inter** for its systematic, utilitarian, and highly readable qualities. It ensures clarity across high-density data views and conversational interfaces. 

Tight letter-spacing is applied to larger headlines to maintain a modern, "compact" feel. For technical metadata or developer-centric search results, **JetBrains Mono** is introduced as a secondary typeface to provide clear differentiation between natural language and structured data.

## Layout & Spacing
The layout follows a **Fluid Grid** model optimized for mobile-first delivery. On mobile, a single-column layout with 16px side margins is standard. As the viewport expands to desktop, the system shifts to a 12-column grid.

- **Mobile:** Single column, 16px margins, 12px vertical rhythm.
- **Desktop:** Centered search container (max-width 800px) for focus, or a split-pane view (30% history/archive, 70% active search) for power users.
- **Spacing:** Based on a 4px baseline grid to ensure alignment across icons and text.

## Elevation & Depth
Depth is communicated through **Tonal Layering** and soft **Ambient Shadows**. Instead of heavy borders, the system uses "Surface Tiers":
- **Level 0 (Background):** Pure white or light gray.
- **Level 1 (Cards/Bubbles):** White with a 1px #E0E0E0 border or a very subtle soft shadow (Y: 2, Blur: 8, Opacity: 0.05).
- **Level 2 (Active Search Bar):** Floats above the content with a more pronounced shadow to indicate focus.
- **Glassmorphism:** Applied to top navigation bars and the multimodal search input background using a `backdrop-filter: blur(12px)` and 80% opacity to maintain context of the content scrolling beneath.

## Shapes
The shape language is consistently **Rounded**. This softens the technical nature of the tool, making it feel more approachable. 
- **Standard UI (Buttons, Inputs):** 8px (0.5rem) corner radius.
- **Containers (Cards, Modals):** 16px (1rem) corner radius.
- **Message Bubbles:** Asymmetric rounding (16px on three corners, 4px on the origin corner) to indicate directionality.
- **Search Bar:** Fully pill-shaped (100px) when inactive, transitioning to `rounded-lg` (16px) when expanded or focused.

## Components
- **Multimodal Search Bar:** A floating pill-shaped container. The left side houses the "Upload/Plus" icon, the center is the text input, and the right contains the "Microphone" and "Sparkle/Submit" buttons.
- **Message Bubbles:** 
  - *User:* Right-aligned, primary blue background, white text.
  - *AI/Archive:* Left-aligned, light gray background, dark navy text, featuring a small "Source" tag and timestamp at the bottom.
- **Media Preview Cards:** Used for image/file results. These feature a 16:9 aspect ratio thumbnail, a bold title, and a sub-row of metadata (file type, date, size) in the `label-md` style.
- **Action Chips:** Low-profile, outline-style buttons with 8px rounding used for quick-filter suggestions (e.g., "Summarize," "Find similar," "Extract text").
- **Source Citations:** Small, interactive badges that appear within or below AI responses, linking directly to the archived source with a "Favicon + Title" format.