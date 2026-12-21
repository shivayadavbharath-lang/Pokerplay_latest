# PokerPro Play — Premium Green Felt (test build)

A private-club poker prototype with a responsive oval nine-seat table. This build uses **virtual chips only**.

## Run in GitHub Codespaces

```bash
npm install
npm start
```

Open the forwarded port **3000** in the Codespaces Ports tab.

## Authentication and roles (updated build)

- Separate **Owner Login** and **Player Login** entry points.
- Mobile number + one-time password (OTP) only; Google and Facebook login are removed.
- Server-side role checks: owner accounts create clubs and access owner controls; player accounts join clubs.
- A mobile number can hold both roles, but the user must explicitly choose the role at sign-in.
- Development mode displays a test OTP in the sign-in screen and logs it on the server. This is for local/Codespaces testing only.
- Production OTP delivery is deliberately blocked until an SMS provider adapter and credentials are configured. Do not deploy publicly with development OTP mode.
- Owner and player account records and access tokens are stored separately in `auth.json`; room/table data remains in `data.json`.

## Included in this test build

- Private club creation and invite-code joining (up to nine seats).
- Club-wide format selected at creation: Texas Hold'em, PLO4, PLO5, or Mixed rotation (Texas → PLO4 → PLO5).
- Five funded players required before the club owner can start a hand.
- Automatic dealer-button rotation after a completed hand.
- Two, four, or five hole cards for the selected variant. Omaha evaluation uses exactly two hole cards and exactly three community cards.
- Authenticated browser session plus seat token to restore the same player seat after refresh/reconnect; room state is saved locally in `data.json` on the server.
- 5% **virtual-chip** rake calculation with a per-hand cap of 4,500 chips for a 10,000-chip starting configuration, or 2,200 chips for a 5,000-chip configuration.
- Owner-only rake report; rake figures are not sent in public table state or player-facing messages.

## Important limits

- **Real-money rake and payment collection are disabled in server code.** The report is a virtual-chip test ledger only. Do not use this prototype to accept deposits, cash-outs, wagers, or real-money rake.
- The JSON persistence is suitable only for a single-process test instance. It is not production-grade storage, does not provide multi-instance consistency, and needs a security review before deployment.
- Session credentials are prototype credentials. Use HTTPS and replace this with a proper authenticated account/session system before any public release.
- Poker rules, side pots, short all-ins, tournament rules, disconnection timing, and edge cases require comprehensive automated and multi-player testing. This is a test build, not a certified poker engine.
- Small blind and big blind are currently fixed at 25/50 for testing.

## Test checklist

1. Create a club and choose each game format in turn.
2. Join with four additional browser sessions; confirm the owner alone can start once five funded seats are present.
3. Confirm Texas deals two cards, PLO4 deals four, and PLO5 deals five.
4. In Omaha, compare showdowns and verify exactly two hole cards plus three board cards are used.
5. Complete hands and confirm the dealer button rotates clockwise.
6. Refresh a seated browser and verify the same seat and chip balance return.
7. Open the rake report as owner; verify other players cannot request or see it.
8. Confirm the UI and server never enable real-money collection.

## Owner chip management (virtual chips)
The club owner can select any seated player and add a whole-chip amount (1 to 1,000,000) from the Owner Chip Management panel. The server permits this only while the table is waiting or after a hand has completed; it rejects requests during preflop, flop, turn, or river. Updated stacks are broadcast to the table. This is virtual-chip test functionality only; real-money collection remains disabled.
