const test = require('node:test');
const assert = require('node:assert/strict');
const { roundComplete, nextActorIndex, markAction } = require('../betting-round');

function player(id, bet, chips = 1000, acted = false) {
  return { id, bet, chips, acted, folded: false, allIn: false, status: 'playing' };
}
function room(players, currentBet = 50) { return { players, currentBet }; }

test('small blind call does not skip big blind option', () => {
  const sb = player('sb', 50, 950, true);
  const bb = player('bb', 50, 950, false);
  const r = room([sb, bb]);
  assert.equal(roundComplete(r), false);
  assert.equal(nextActorIndex(r.players, 0, r.currentBet), 1);
});

test('big blind check completes preflop and advances', () => {
  const sb = player('sb', 50, 950, true);
  const bb = player('bb', 50, 950, false);
  const r = room([sb, bb]);
  markAction(r.players, bb, 'check', 0, 50);
  assert.equal(roundComplete(r), true);
});

test('a raise reopens action for the other player', () => {
  const sb = player('sb', 100, 900, true);
  const bb = player('bb', 50, 950, true);
  const r = room([sb, bb], 100);
  markAction(r.players, sb, 'raise', 0, 50);
  assert.equal(bb.acted, false);
  assert.equal(nextActorIndex(r.players, 0, r.currentBet), 1);
});

test('folded and all-in players do not block round completion', () => {
  const sb = player('sb', 50, 0, true); sb.allIn = true;
  const bb = player('bb', 50, 900, true);
  const folded = player('folded', 0); folded.folded = true;
  assert.equal(roundComplete(room([sb, bb, folded])), true);
});

test('full all-in raise reopens action', () => {
  const a = player('a', 150, 0, true); a.allIn = true;
  const b = player('b', 50, 950, true);
  markAction([a, b], a, 'allin', 100, 50);
  assert.equal(b.acted, false);
});

test('short all-in raise does not reopen action', () => {
  const a = player('a', 80, 0, true); a.allIn = true;
  const b = player('b', 50, 950, true);
  markAction([a, b], a, 'allin', 30, 50);
  assert.equal(b.acted, true);
});
