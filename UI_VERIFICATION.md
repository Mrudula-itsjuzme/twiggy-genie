# UI verification

## Viewports

Tested in Chromium with the following configured viewport widths and heights:

- 390 x 844
- 768 x 1024
- 1280 x 800
- 1440 x 900
- 1920 x 1080

All five viewports reported zero document horizontal overflow. Desktop discovery uses three workspace columns at 1280px and above. Tablet and mobile use compact layouts with a two-row top navigation and persistent cart indicator.

## Light/dark themes

- Warm ivory/light surfaces and near-black/dark surfaces verified.
- Dark desktop discovery, cart, conversation, and modal surfaces use the warm charcoal design token system.
- Mobile dark-mode control remains accessible in the top actions.

## Major screens inspected

- Authentication
- Desktop discovery
- Desktop conversation with MCP context
- Desktop dark discovery
- Mobile discovery
- Mobile taste-profile dialog
- Mobile cart bottom sheet
- Simulated order-tracking dialog

## Functional checks

- Sign in and sign out
- Catalogue loading
- Restaurant filtering
- Favorites
- Cart add and quantity controls
- Delivery address
- Explicit confirmed checkout
- Simulated order tracking
- Reorder and cancel actions
- Missing LLM-provider error state

The live provider remains a credential blocker. The UI now presents provider failures as a specific 503 configuration error rather than a simulated chat response.
