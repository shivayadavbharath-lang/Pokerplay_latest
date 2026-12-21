# PokerPro Play build status

This is a prototype/test build, not a production-certified poker platform.

## Included
- Separate owner/player login portals with mobile OTP only; Google and Facebook login removed.
- Server-side role authorization for club creation (owner) and table joining (player).
- Account records and access tokens persisted in `auth.json` separately from table state.
- Development OTP displayed in UI for testing; production OTP is blocked until an SMS provider integration is configured.
- Premium oval green-felt table with nine seats.
- Club game format selection: Texas Hold'em, PLO4, PLO5, or mixed rotation.
- Owner-controlled hand start and dealer-button rotation.
- Virtual-chip rake calculation and owner-only virtual rake report.
- Owner-only chip allocation/top-up for any seated player, permitted only between hands (waiting/showdown). Server-side validation rejects top-ups during an active hand.
- Basic session resume and single-process JSON room persistence.
- Real-money rake/payment collection remains hard-disabled.

## Validation
- `node --check server.js` passed.
- `node --check public/app.js` passed.
- ZIP integrity checked after packaging.
- Dependencies were not installed and the app was not live/multiplayer tested in this environment. Run `npm install` and test in Codespaces.

## Known limitations
- SMS OTP delivery is not yet connected to an SMS provider. Development OTP mode is not suitable for production.
- Subscription billing and external payment collection are not enabled in this build.

- Poker engine and settlement are prototype-level; side pots, short all-ins, tournament rules, and edge cases require further implementation and testing.
- Fixed blinds: 25/50.
- JSON persistence is intended for a single-process prototype, not production or multiple server instances.
- Session handling needs proper authentication, secure token handling, and HTTPS before any public deployment.
- Chip allocation is virtual test functionality only.
