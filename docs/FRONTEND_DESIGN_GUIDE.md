# AI Agent Brief: Apply the DWBI Visual Theme

Use this brief when implementing the School DWBI visual theme in another existing application. Treat it as a design and styling task: adapt the theme to the target application's framework and preserve its existing features, content, routes, and behavior.

## Agent instructions

1. Inspect the target repository before editing. Identify its framework, global styles, component library, layout shell, theme support, and existing design tokens.
2. Apply the visual language and palette below using the target application's established styling approach. Map the tokens to its existing theme mechanism where possible; do not introduce a second styling system just for this change.
3. Update shared styles and reusable components first, then apply them consistently across the existing application. Keep the work generic across the product; do not redesign around any single page, chart, or feature.
4. Preserve all existing functionality and content. Do not remove routes, controls, data, or behavior to make styling easier. Avoid unrelated refactors and new dependencies.
5. Support both light and dark appearances if the target application already supports themes. If it does not, establish the light theme and make the shared tokens straightforward to extend with the dark values below.
6. Validate the result using the target repository's existing checks. Inspect representative screens in each supported theme and at desktop and narrow window widths. Report changed files, checks run, and any incomplete areas.

## Visual direction

Create a calm, polished, desktop-first workspace for administrators. It should feel clear, dependable, and information-focused rather than decorative. Use cool neutral backgrounds, clean surfaces, deep charcoal text, and emerald accents. Use restrained borders, rounded corners, and shadows to define hierarchy. Maintain consistent spacing and clear visual hierarchy throughout the application.

## Theme tokens

Create semantic tokens in the target application's existing theme system. These values are the reference palette; translate their naming or syntax to fit the target stack.

### Light theme

| Purpose | Reference value |
|---|---|
| Main background | `#f5f6fb` |
| Sidebar / card / elevated surface | `#ffffff` |
| Muted surface | `#f1f2f9` |
| Inset surface | `#f8f9fd` |
| Inverse surface / primary text | `#18182b` |
| Secondary text | `#4b5563` |
| Muted text | `#71758a` |
| Main border | `#e2e4f0` |
| Input border | `#cbd0e1` |
| Focus border | `#059669` |
| Primary accent | `#059669` |
| Primary hover | `#047857` |
| Primary subtle surface | `#ecfdf5` |
| Primary muted | `#a7f3d0` |

### Dark theme

| Purpose | Reference value |
|---|---|
| Main background | `#090a12` |
| Sidebar | `#070810` |
| Card surface | `#111421` |
| Muted surface | `#1a1e30` |
| Elevated surface | `#141827` |
| Inset surface | `#0c0e19` |
| Inverse surface / main text | `#f4f5ff` |
| Secondary text | `#c5c9dc` |
| Muted text | `#969bb3` |
| Main border | `#292e46` |
| Input border | `#343a55` |
| Focus border / bright emerald accent | `#34d399` |
| Primary subtle surface | `#12352b` |
| Primary muted | `#1f5946` |

Maintain readable contrast when mapping these colors. In particular, choose an emerald treatment that remains visible on both light and dark surfaces.

### Semantic status colors

Use semantic names so status meaning does not depend on a particular page or component.

| Status | Light foreground / accent | Light surface | Dark foreground / accent | Dark surface |
|---|---|---|---|---|
| Success | `#16a34a` | `#dcfce7` | `#4ade80` | `#14271a` |
| Warning | `#d97706` | `#fef3c7` | `#fbbf24` | `#30250e` |
| Danger | `#dc2626` | `#fee2e2` | `#f87171` | `#301817` |
| Info | `#0284c7` | `#e0f2fe` | `#38bdf8` | `#122338` |

Add matching semantic border colors if the target design system uses them. Never use color alone to convey status.

## Typography and surfaces

- Use **Plus Jakarta Sans** when it is already available or can be added through the target application's normal font-loading approach. Otherwise use a clean system sans-serif; do not add a dependency solely for typography.
- Use a clear type scale and restrained weights. Keep body text readable and supporting text secondary without making it low-contrast.
- Use moderately rounded corners: reference radii are 8px, 12px, and 18px for small, medium, and large surfaces.
- Use subtle, low-contrast shadows sparingly. Prefer borders and surface contrast to separate adjacent content.
- Avoid decorative gradients, excessive shadows, unnecessary nested containers, and competing accent colors.

## Interaction and responsive behavior

- Keep the target application's existing navigation and information architecture. Style it consistently rather than replacing it.
- Provide clear hover, focus, active, selected, and disabled states for interactive elements.
- Preserve visible keyboard focus, accessible names, associated form labels, and sufficient contrast in both themes.
- Keep layouts readable at desktop sizes and adapt to narrower windows without clipping essential content or actions.
- Use consistent visual treatments for loading, empty, success, and error states where they exist.
- Keep transitions subtle and respect reduced-motion preferences.

## Completion checklist

- The application retains its existing routes, features, content, and behavior.
- Shared theme tokens are used instead of scattered hard-coded colors.
- Surfaces, text, borders, and focus states remain legible in every supported theme.
- Existing screens and reusable components have a consistent visual treatment.
- The interface remains usable with keyboard navigation and at narrower widths.
- Relevant existing build, lint, type-check, or test commands pass; any failures or unverified items are reported clearly.
