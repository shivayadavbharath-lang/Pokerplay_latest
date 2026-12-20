# ACEGRID Functional Requirements
**Source of truth:** the three supplied StackBook manuals. These requirements define ACEGRID's intended behaviour for every club. A feature is not complete merely because a similarly named screen exists; it must satisfy the workflow, role permissions, data rules and acceptance checks below.

## Source manuals
1. **StackBook_Front_Desk_Manual.pdf** — Front Desk tablet, check-in/out, first visits and ID, messages, staff clock, staff administration, roster, hours, pay, advances, payslips, tips, leaderboard, training and routines.
2. **StackBook_Cage_and_Cashier_Manual.pdf** — Cage setup, shifts, buy-ins/rebuys/cash-outs, pending floor entries, float, expenses, wallets, settlement, ledger, reconciliation, reports, alerts, operator oversight and trial balance.
3. **StackBook_Kitchen_Manual.pdf** — Player ordering, kitchen tablet, order approval and fulfilment, menu, portions, stock/supplies, purchasing, stores workflows, alerts, food costing, reports and table-close reporting.

## Platform-wide requirements
- **TEN-001 Multi-club tenancy:** each club has separate players, staff, devices, tables, orders, money, reports, settings and audit history. No club may read or mutate another club's records.
- **TEN-002 Club context:** every staff login and linked device is assigned to one club (or an explicitly authorised multi-club role). Club identity is visible in the UI.
- **TEN-003 Role permissions:** enforce permissions on the server, not only by hiding controls. Owner/partner/manager, floor, front desk, cashier, kitchen and stores roles have distinct access.
- **TEN-004 Auditability:** record actor, role, club, timestamp, action, target and reason for consequential actions. Preserve financial history; correct with reversal entries rather than deleting.
- **TEN-005 Club day:** operational reports use the configured club business-day boundary (manual default 06:00–06:00).
- **TEN-006 Privacy:** player-facing and front-desk screens never expose wallet balances, buy-ins, cash-outs or food prices. Kitchen staff and players do not see food price/cost fields.
- **TEN-007 Device security:** pairing codes are single-use, short-lived and rate-limited; devices can be named, listed, unpaired/revoked and cannot access another club or role.

## A. Front Desk requirements
### A1. Reception device and appearance
- FD-001 Owner/authorised manager can pair one or more reception tablets to a selected club using a one-time 8-character code with expiry and failed-attempt lockout.
- FD-002 Reception device supports camera checks for front-camera staff punches and rear-camera ID capture; missing camera must not silently lose attendance.
- FD-003 Reception display is configurable per club: crest/name, headline, second line, room counts, live games/free seats/waitlists and next tournament.
- FD-004 Display uses a rotating/short-lived scan code; kiosk returns to home after inactivity and retries after connection loss.
- FD-005 Owner can view device online/offline/last-seen state and revoke or replace a device.
- FD-006 Reception supports club-specific country code/currency/branding; the tablet never displays money.

### A2. Player arrival and identity
- FD-010 Existing players can check in by scanning the live code or entering mobile number; show available table/waitlist guidance.
- FD-011 Players can check out by scanning or entering their mobile number; update the club's On Floor Now list.
- FD-012 First-time visitors provide name, date of birth, ID type/details and ID photo; allow entry immediately while ID review remains pending.
- FD-013 First-visit ID review compares submitted identity details and photos; allow approve/check or request a new submission, with reviewer and timestamp.
- FD-014 Missing ID details prevent approval. Rejected/unreviewed first-visit identity data is removed according to the manual's retention window.
- FD-015 Removed players returning can be identified and handled without creating duplicate records.
- FD-016 Suspended players receive a discreet instruction to see the desk; floor manager is alerted; desk cannot itself lift suspension.
- FD-017 Membership paid-until/expired status is informational at reception and must not block check-in; direct renewal to the cage.
- FD-018 Desk can issue a one-use six-digit player sign-in code after staff PIN verification and confirming the player in person; code expires after 10 minutes.

### A3. Player messages
- FD-020 Front Desk and permitted management/floor roles can read and reply to player chats, use ready replies, mark conversations done and see unread counts.
- FD-021 Messages are for seats, timing and assistance; never expose or discuss money, credit or amounts.
- FD-022 Cashiers, kitchen, dealers, stores and silent partners do not receive message access.

### A4. Staff clock and staff administration
- FD-030 Staff clock supports PIN + photo punches for clock-in, break start, return from break and clock-out; staff sees today's shift after PIN.
- FD-031 Punches record timestamp, club-day, staff identity and photo where available; camera failure is flagged for manager review rather than blocking the punch.
- FD-032 Automatically close abandoned open shifts and surface them under a manager's Needs you queue.
- FD-033 Staff page supports team roster, role, club, contact details, active status, PIN create/change/reset and staff removal while preserving historical pay records.
- FD-034 Owners, co-operators, working partners and managers can add permitted staff; only owner/co-operator/working partner can add managers or alter manager roster/pay approval as defined by role matrix.
- FD-035 Weekly roster supports shifts, days off and leave; compare planned shifts with actual clock punches and flag late, absent and short shifts.
- FD-036 Hours are calculated from clock punches less breaks; do not permit manual typing of hours as the source of truth.
- FD-037 Pay terms and pay sheets calculate wages from approved hours and applicable tips/advances; provide period totals and per-person detail.
- FD-038 Authorised manager approves pay; cashier pays approved wages once at the cage; payment creates a payslip and records the cashier/payment rail.
- FD-039 Staff advances are recorded and deducted from later pay; cashier pays approved advances.
- FD-040 Support dealer/service tips, tip allocation and staff leaderboard.
- FD-041 Provide training academy/training records as described by the manual.
- FD-042 Provide staff routines and weekly owner/manager checklists.

## B. Cage & Cashier requirements
### B1. Setup and permissions
- CG-001 Configure cage mode (casino/normal/social as applicable), chip denominations/float, payment rails, club accounts, rake/money settings and role visibility.
- CG-002 Cashier has a dedicated login and shift-bound cashier workspace; owner/partners/managers have oversight screens.
- CG-003 Every transaction identifies the cashier/floor/staff member who initiated it and the cashier who confirmed/paid it.

### B2. Cashier shift
- CG-010 Cashier opens shift with opening cash drawer and chip-vault counts; retain opening values.
- CG-011 Shift dashboard shows pending entries, money in/out by cash/UPI/bank, credit issued/repaid, chips out/back and alerts.
- CG-012 Cashier can hand over to a named incoming cashier or close vault; closing requires physical cash and chip-denomination counts.
- CG-013 Prevent shift close/handover while pending cage entries remain unresolved.
- CG-014 Calculate expected drawer/vault, record variance and reason, preserve shift notes and handover history.

### B3. Transactions and approvals
- CG-020 New Transaction supports buy-in, cash-out and expense, with player search by name/phone and table/seat context.
- CG-021 Window buy-in records player, amount, payment rail/account/reference, notes and credits wallet/chips immediately after confirmation.
- CG-022 Floor seating buy-in, rebuy and cash-out enter a pending cashier inbox where required by club mode; cashier confirms or rejects with reason and floor alert.
- CG-023 Rejected buy-in/rebuy/cash-out restores the correct player/table state and informs the originating floor manager.
- CG-024 Cash-out routes chips back and money out with correct payment rail, wallet and credit accounting.
- CG-025 Floor-originated wallet top-up and wallet-to-table transfer use explicit pending approval where configured; cashier-originated wallet top-up is immediate.
- CG-026 Zero chip-out can be completed by floor without cashier approval; positive chip-outs follow the configured approval process.
- CG-027 Cashier can record offloads against outstanding markers/credit.
- CG-028 Buy-in corrections (amount change, player reassignment, rebuy undo) require cashier review and approval/rejection.
- CG-029 Promo chips are separately identified, attributable and reportable.

### B4. Wallets, credit and settlement
- CG-030 Player card shows wallet, credit/marker, amounts owed, winnings held and recent cage history to permitted roles.
- CG-031 Settle & Wallets supports collect credit, pay winnings, settle net difference and wallet movement.
- CG-032 Offload chips against marker/credit and preserve the marker balance.
- CG-033 Player wallet balances reconcile to immutable ledger entries; wallet balances are excluded from cashier drawer totals.

### B5. Ledger, expenses and corrections
- CG-040 Money Ledger records all entries, actor, timestamp, payment instrument/account, reference, source and status; filters and shift history are available.
- CG-041 Expenses can be submitted by authorised floor/management, paid from cage and tracked until operator checks them.
- CG-042 Expense reversal is performed from expense workflow; floor submitter receives payment notification.
- CG-043 Window deposit/cash-out voids require reason and are time/role limited; no void after shift close. Table entries are corrected on Floor.
- CG-044 Plain ledger reversals create opposite entries; money-out reversals require a second-person countersign.
- CG-045 Float top-up/movement is separately recorded with source, destination and actor.

### B6. Reports, alerts and operator oversight
- CG-050 Cage reports support shift/day summaries, payment method totals, cash/chip variances, credit, wallets, expenses and audit details.
- CG-051 Alerts notify cashiers about new pending floor entries and stale/overdue shifts; floor/owner receive floor-only alerts.
- CG-052 Owner/partners/managers can inspect cage activity, confirm cage-paid expenses, approve staff pay, settle credit/winnings and view trial balance.
- CG-053 Trial balance and instrument position reconcile cash, UPI, bank, player wallet liabilities, markers, winnings and club position.

## C. Kitchen requirements
### C1. Setup, pairing and menu
- KT-001 Owner/authorised manager can enable kitchen and configure approval policy, floor approval, waiting-time thresholds, stock/portion options, close-count owner, alerts and auto-delivery policy.
- KT-002 Pair multiple kitchen tablets to a selected club with one-use expiring codes; list, name, monitor and revoke devices.
- KT-003 Kitchen tablet supports full-screen always-awake kiosk behaviour, sound/chime, offline retry and queued state updates.
- KT-004 Menu supports up to 40-character categories and archived (not hard-deleted) categories/dishes/supplies.
- KT-005 Dish fields: name, category, ingredients, diet (Veg/Non-veg/Egg), allergens, photo, player-facing availability, operator-only price and optional cost to make.
- KT-006 Prices/costs never appear in player app or kitchen tablet; menu prices are locked to order/service date for historical reporting.
- KT-007 Menu availability and sold-out status are controllable by authorised roles; kitchen tablet editing is configurable.

### C2. Player ordering and order lifecycle
- KT-010 Only seated players can open food/drink menu and place orders from their player app; orders carry club, table, seat and player identity.
- KT-011 Player sees item details/allergens and order status but no prices; player may cancel only before kitchen START.
- KT-012 Optional manager approval holds orders in Needs approval; owner/partners/managers approve/reject, floor only if explicitly enabled; rejection reason is shown to player.
- KT-013 Kitchen board separates NEW, PREPARING, ON THE WAY and DONE/DELIVERED orders; new orders chime and show a banner.
- KT-014 Kitchen can START, SEND OUT, DELIVER and decline with reason (sold out, kitchen closing, other); each transition is timestamped and attributed.
- KT-015 Late NEW/approval tickets become amber then red based on configured wait; floor/approver is alerted.
- KT-016 If kitchen tablet sleeps/offlines, kitchen remains open and queued orders appear/print after reconnect; floor alerted if tablet unseen while orders wait.
- KT-017 Seat changes/player leaving are reflected on open tickets; delivered order may auto-deliver after configured 30-minute on-the-way period.
- KT-018 Player can confirm GOT IT; delivered order moves to Done; retain order history.

### C3. Portions, stock and stores
- KT-020 Optional portions per dish decrement on delivered order; at zero mark sold out and restore when portions are added.
- KT-021 Supplies use defined units (piece, kg, g, litre, ml, packet, box, bottle, dozen, bunch), warn levels and on-hand quantities.
- KT-022 Record stock put-in, thrown-away and close counts with staff, quantity, timestamp and source; distinguish thrown-away from used.
- KT-023 Close count can be chef-on-tablet or Stores-entered chef sheet, with one close count per club business day and cutoff rules.
- KT-024 Derive usage from opening/previous count + put-ins - wastage - closing count; flag unusual usage and low stock.
- KT-025 Stores page supports low-stock needs, buying list, supplier purchases, bill/photo capture, purchase price, mark received and fulfil/close requests.
- KT-026 Purchases with cost create the appropriate Food & Beverage/Kitchen Supplies expense according to club mode; tablet quantity-only put-ins require later pricing.
- KT-027 Morning count compares against chef close count and alerts owner for material shortages (manual threshold 10%).
- KT-028 Archive supplies/dishes/categories to preserve historic reports.

### C4. Kitchen reports and integration
- KT-030 Kitchen report supports 7/30-day ranges, by-day orders/deliveries/declines/cancellations/items, median delivery time, orders by hour, top 20 items, sold-out demand and decline reasons.
- KT-031 Money-authorised roles additionally see food bill, % of rake, bought, wastage value, missing prices/costs, food cost/profit and outside-kitchen club share; these are informational and not duplicated as expenses/income.
- KT-032 Floor page shows late orders, offline kitchen and configured low-stock needs to permitted roles.
- KT-033 Live table session shows open kitchen orders by seat/player/status/age/items/approver.
- KT-034 Table-close report lists each player's dishes/status and permitted financial details; food bill is shown beside net rake, never deducted from rake.
- KT-035 Morning notes and monthly menu checks surface buying list, food-cost note, unusual usage, dishes without price/cost and demand while sold out.

## Implementation and acceptance policy
- Status values: **Not audited**, **Missing**, **Partial**, **Implemented**, **Tested**. A UI label or route alone is not proof of completion.
- A requirement becomes **Implemented** only when the complete user workflow, server-side permission checks, persistence, club scoping, audit trail and error paths are present.
- A requirement becomes **Tested** only after automated or repeatable end-to-end tests pass for allowed and denied roles, persistence/restart, edge cases and cross-club isolation.
- Current baseline review (2026-12-20): existing code contains partial player registration/KYC, floor/table operations, basic wallet transaction flows, basic kitchen menu/order/stock/report routes, club registry and linked-device foundation. It does **not** yet demonstrate complete manual coverage. Front Desk kiosk/check-in messaging and full staff/pay/roster; full cage shift/settlement/reconciliation/trial balance; full kitchen purchasing/stores/close-count/advanced reports; and tenant-wide data isolation remain gaps to audit and implement.
- Implementation order: (1) tenancy + role/security foundations, (2) Front Desk and staff workflows, (3) Cage/Cashier ledger and shift workflows, (4) Kitchen player-to-tablet-to-stores workflows, (5) reporting and integrations, (6) automated end-to-end acceptance suite.

## Implementation progress update — 2026-12-20
The following additional first-pass workflows have been committed after the baseline review:
- Cashier shift open/close endpoints with opening and physical closing cash/chip counts, variance fields, audit entries and a guard against closing with pending chip approvals; cashier UI controls are wired.
- Expense submission and cashier payment endpoints with status and actor attribution.
- Front-desk-specific check-in/check-out endpoints with seated-player checkout protection.
- Staff break start/end endpoints with PIN verification and attendance event storage.
- Kitchen stores purchase and low-stock endpoints, plus a daily close-count endpoint and history endpoint.
- Kitchen stores/close-count endpoints were aligned to the existing stock model's `quantity` field.

**Still not complete or verified:** the cashier shift UI and all new routes have not yet been run in the user's Codespace; front-desk check-in/out controls are not yet wired into the reception screen; kitchen purchase and close-count controls are not yet wired into the kitchen screen; full staff roster/pay/advances/tips/training/routines remain; cage handover, complete transaction/reconciliation/trial balance remain; full kitchen costing, report and stores workflows remain; player chat/OTP and other manual-specific reception features remain; and multi-club tenant isolation is still not implemented. Do not mark these requirements Tested until end-to-end verification passes.


## UI wiring update — 2026-12-20
A further first-pass UI integration has been committed:
- Front Desk now has a checked-in player list with check-out controls, plus approved/not-checked-in players with check-in controls, calling the dedicated Front Desk endpoints.
- Kitchen tablet now has a supply close-count panel and recent close-count history.
- Owner workspace now has a Stores panel for received supply purchases (quantity, unit cost, supplier and invoice reference), low-stock needs and purchase history.

These additions are **not yet end-to-end tested**. Known limitations remain:
- Stores purchases currently create and receive the purchase in one action; a separate ordered/received workflow and bill-photo capture are not yet implemented.
- Close-count currently uses the server's calendar date rather than the configured 06:00 club-day boundary.
- Front Desk player check-in list uses the approved-player state already in the existing player model; first-visit ID type/details and retention workflow remain incomplete.
- Staff breaks, roster, pay, advances, tips, training and routines still need full UI and workflow coverage.
- Player chat, six-digit one-time player sign-in, reception display configuration and rotating scan token remain.
- Cashier shift handover, denomination-level counts, full settlement, marker accounting, reversal/countersign, reconciliation and trial balance remain incomplete.
- Kitchen menu metadata, player-facing seated-only ordering enforcement, full ticket status flow, offline recovery, costing and reports remain incomplete.
- Multi-club data isolation is not implemented. New clubs must remain in setup and must not be used for live club operations until tenancy is enforced across every data route and token.
- No runtime or end-to-end test has been run for this UI wiring. Do not mark these requirements Tested.
