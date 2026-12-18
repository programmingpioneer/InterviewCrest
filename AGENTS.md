# InterviewCrest agent instructions
Read docs/MASTER_PROMPT.md and all project documents before implementation. Respect release HOLD and preserve original reference. No production changes without owner approval.

## Mandatory responsive acceptance
Every page must support 320, 360, 390, 430, 768, 1024, 1366, 1440 and 1920 CSS px, with portrait/landscape checks where relevant. Check navigation, forms, tables, touch targets, keyboard access, readable text, overflow and browser errors. Record actual coverage and unverified devices; do not claim universal compatibility.

## Portrait and landscape layout
For each new page, verify the nine required widths in portrait-sized viewports and representative short landscape viewports (844x390 and 1024x768). Content must remain vertically reachable with natural scrolling, no unintended horizontal overflow, clipped controls, overlap or fixed-height content traps. Use responsive minmax grids, wrapping labels, readable spacing and keyboard focus. Check both orientations and actual interaction states, not just initial render.

## Purposeful professional UI
Owner requirement: avoid generic vibe-coded appearance. Use restrained shared typography, iconography, spacing, alignment, meaningful page-specific layout, no decorative card stacks, gratuitous gradients, fake metrics or motion. Login/register/OTP/recovery/reset should fit the viewport when practical; remove redundant sections and spacing, not necessary content. Never hide overflow to mask layout bugs; permit natural scrolling for small/short screens, mobile keyboards, validation errors and zoom. Test short landscape, 200% zoom, reachable submit and errors. Live/Text Interview should prioritize task controls and appropriate transcript scrolling. Audit actual rendered pages, not only width checks.

## Dedicated public destinations
Primary public navigation and product CTAs must open dedicated routes containing corresponding feature content, not jump to sections on the landing page. Preserve in-page skip links and useful accessibility/content anchors where appropriate. No inactive fake destinations, copied branding, unimplemented promises, fake metrics or payment links. Use concise landing overview and page-specific information.
