# MILK MAID Mini App — Phase 1 foundation

Static, mobile-first interface for the Telegram Mini App.

## Files
- `index.html` — page structure and Telegram Web App SDK
- `styles.css` — black-and-white luxury maid-inspired styling
- `app.js` — Telegram Web App initialization and navigation

## Current status
Visual foundation only. It does not yet read member balances, display private content, take payments, create bookings, or call the bot database. Those features require a secure backend in later phases.

Telegram user details shown here are for the greeting only. Never trust `initDataUnsafe` or a browser-supplied user ID for authentication or payments. The backend must validate Telegram's signed `initData` before returning member data or accepting actions.

The hero currently uses a CSS placeholder background. Replace it with the owner's approved, edited MILK MAID photo once the final image file is supplied and committed.

Host over HTTPS before configuring a Telegram Mini App URL. Do not connect production data or change the live Railway service as part of this static phase.
