'use strict';
const { test } = require('node:test');
const assert = require('node:assert/strict');
const { evaluateFive, evaluateHand, compareRankings, buildSidePots, awardSidePots, nextStreet, createHand, act, settleHand } = require('../poker-engine');

test('five-card evaluator ranks straight flush above quads', () => {
  assert.equal(compareRankings(evaluateFive(['9s','8s','7s','6s','5s']), evaluateFive(['As','Ah','Ad','Ac','2s'])), 1);
});
test('wheel straight is five-high and loses to six-high straight', () => {
  assert.equal(compareRankings(evaluateFive(['As','2h','3d','4c','5s']), evaluateFive(['2s','3h','4d','5c','6s'])), -1);
});
test('Texas chooses the best five from seven', () => {
  const rank = evaluateHand('TEXAS', ['As','Kd'], ['Ah','Ad','Ac','2s','3d']);
  assert.deepEqual(rank.slice(0, 2), [7, 14]);
});
test('Omaha must use exactly two hole cards and three board cards', () => {
  const rank = evaluateHand('PLO4', ['As','Ks','Qs','Jd'], ['Ts','9s','8d','2c','3h']);
  assert.notEqual(rank[0], 5);
});
test('PLO5 requires five hole cards', () => {
  assert.throws(() => evaluateHand('PLO5', ['As','Ks','Qh','Jd'], ['Ts','9s','8s']), /exactly 5 hole cards/);
});
test('duplicate cards are rejected', () => {
  assert.throws(() => evaluateHand('TEXAS', ['As','Kd'], ['As','2h','3d']), /Duplicate cards/);
});
test('side pots separate main pot and side pot eligibility', () => {
  const result = buildSidePots([
    { id: 'A', committed: 100, folded: false },
    { id: 'B', committed: 200, folded: false },
    { id: 'C', committed: 200, folded: false }
  ]);
  assert.deepEqual(result.pots.map(p => [p.amount, p.eligiblePlayerIds]), [[300, ['A','B','C']], [200, ['B','C']]]);
  assert.deepEqual(result.refunds, []);
});
test('uncalled excess is returned rather than awarded as a side pot', () => {
  const result = buildSidePots([
    { id: 'A', committed: 100, folded: false },
    { id: 'B', committed: 250, folded: false }
  ]);
  assert.deepEqual(result.pots.map(p => p.amount), [200]);
  assert.deepEqual(result.refunds, [{ playerId: 'B', amount: 150 }]);
});
test('folded player contributes to pot but cannot win it', () => {
  const result = buildSidePots([
    { id: 'A', committed: 100, folded: true },
    { id: 'B', committed: 100, folded: false }
  ]);
  assert.deepEqual(result.pots[0].eligiblePlayerIds, ['B']);
});
test('tied side-pot winners split chips and odd chip goes by seat order', () => {
  const players = [
    { id:'B', seat:2, committed:101, folded:false, cards:['As','Kd'] },
    { id:'A', seat:1, committed:101, folded:false, cards:['Ah','Kc'] },
    { id:'C', seat:3, committed:101, folded:true, cards:[] }
  ];
  const result = awardSidePots(players, 'TEXAS', ['2s','3h','4d','8c','9s']);
  assert.deepEqual(result.pots[0].winnerIds, ['A','B']);
  assert.equal(result.payouts.A, 152);
  assert.equal(result.payouts.B, 151);
});
test('street progression is ordered and stops at showdown', () => {
  assert.equal(nextStreet('preflop'), 'flop');
  assert.equal(nextStreet('flop'), 'turn');
  assert.equal(nextStreet('turn'), 'river');
  assert.equal(nextStreet('river'), 'showdown');
});
test('heads-up starts with dealer small blind and dealer acts first preflop', () => {
  const state = createHand([{id:'A',seat:0,chips:1000},{id:'B',seat:1,chips:1000}], {variant:'TEXAS',dealerId:'A'});
  assert.equal(state.players[0].roundBet, 25);
  assert.equal(state.players[1].roundBet, 50);
  assert.equal(state.turnId, 'A');
});
test('preflop calls and checks advance to a three-card flop', () => {
  const state = createHand([{id:'A',seat:0,chips:1000},{id:'B',seat:1,chips:1000}], {variant:'TEXAS',dealerId:'A'});
  act(state,'A',{type:'call'});
  act(state,'B',{type:'check'});
  assert.equal(state.phase,'flop');
  assert.equal(state.board.length,3);
  assert.equal(state.turnId,'B');
});
test('a fold ends the hand without falsely requiring a showdown board', () => {
  const state = createHand([{id:'A',seat:0,chips:1000},{id:'B',seat:1,chips:1000}], {variant:'TEXAS',dealerId:'A'});
  act(state,'A',{type:'fold'});
  assert.equal(state.phase,'showdown');
  const result=settleHand(state);
  assert.equal(result.payouts.B,75);
  assert.equal(state.handComplete,true);
});
test('PLO5 enforces the physical deck player limit', () => {
  const players=Array.from({length:9},(_,i)=>({id:String(i),seat:i,chips:1000}));
  assert.throws(()=>createHand(players,{variant:'PLO5',dealerId:'0'}),/at most 8 players/);
});
test('pot-limit Omaha rejects a raise larger than the pot limit', () => {
  const state = createHand([{id:'A',seat:0,chips:1000},{id:'B',seat:1,chips:1000}], {variant:'PLO4',dealerId:'A'});
  assert.throws(()=>act(state,'A',{type:'raise',amount:1000}),/Pot-limit maximum raise/);
});
test('a normal hand runs flop, turn, river, then showdown', () => {
  const state = createHand([{id:'A',seat:0,chips:1000},{id:'B',seat:1,chips:1000}], {variant:'TEXAS',dealerId:'A'});
  act(state,'A',{type:'call'}); act(state,'B',{type:'check'});
  assert.equal(state.phase,'flop');
  act(state,'B',{type:'check'}); act(state,'A',{type:'check'});
  assert.equal(state.phase,'turn');
  act(state,'B',{type:'check'}); act(state,'A',{type:'check'});
  assert.equal(state.phase,'river');
  act(state,'B',{type:'check'}); act(state,'A',{type:'check'});
  assert.equal(state.phase,'showdown');
  assert.equal(state.board.length,5);
});
test('all-in betting runs out the board only after remaining players respond', () => {
  const state = createHand([
    {id:'A',seat:0,chips:100},
    {id:'B',seat:1,chips:200},
    {id:'C',seat:2,chips:300}
  ], {variant:'TEXAS',dealerId:'A'});
  assert.equal(state.turnId,'A');
  act(state,'A',{type:'allin'});
  assert.equal(state.phase,'preflop');
  assert.equal(state.turnId,'B');
  act(state,'B',{type:'allin'});
  assert.equal(state.phase,'preflop');
  assert.equal(state.turnId,'C');
  act(state,'C',{type:'call'});
  assert.equal(state.phase,'showdown');
  assert.equal(state.board.length,5);
});

test('main pot and side pot can have different winners', () => {
  const players = [
    { id:'A', seat:0, committed:100, folded:false, cards:['As','Ah'] },
    { id:'B', seat:1, committed:200, folded:false, cards:['Ks','Kh'] },
    { id:'C', seat:2, committed:200, folded:false, cards:['Qs','Qh'] }
  ];
  const result=awardSidePots(players,'TEXAS',['2s','3h','4d','8c','9s']);
  assert.deepEqual(result.pots.map(p=>p.winnerIds), [['A'],['B']]);
  assert.equal(result.payouts.A,300);
  assert.equal(result.payouts.B,200);
  assert.equal(result.payouts.C,0);
});
test('PLO5 hand evaluation accepts five hole cards and enforces Omaha selection', () => {
  const rank=evaluateHand('PLO5',['As','Ks','Qh','Jd','Tc'],['2s','3s','4s','8c','9d']);
  assert.equal(rank[0],5);
});

test('a player leaving out of turn is removed from pending action safely', () => {
  const { createHand, forceFold } = require('../poker-engine');
  const state=createHand([
    {id:'A',seat:0,chips:1000},
    {id:'B',seat:1,chips:1000},
    {id:'C',seat:2,chips:1000}
  ],{variant:'TEXAS',dealerId:'A'});
  const current=state.turnId;
  const leaving=state.pending.find(id=>id!==current);
  forceFold(state,leaving);
  assert.equal(state.players.find(p=>p.id===leaving).folded,true);
  assert.equal(state.turnId,current);
  assert.equal(state.pending.includes(leaving),false);
});

test('a remaining player can win a side pot when every contributor to it folded', () => {
  const result=buildSidePots([
    {id:'A',committed:200,folded:true},
    {id:'B',committed:200,folded:true},
    {id:'C',committed:100,folded:false}
  ]);
  assert.deepEqual(result.pots.map(p=>p.eligiblePlayerIds), [['C'],['C']]);
});

test('a short all-in does not reopen raising for players who already acted', () => {
  const state=createHand([
    {id:'A',seat:0,chips:200},
    {id:'B',seat:1,chips:1000},
    {id:'C',seat:2,chips:1000}
  ],{variant:'TEXAS',dealerId:'A'});
  act(state,'A',{type:'call'});
  act(state,'B',{type:'call'});
  act(state,'C',{type:'check'});
  act(state,'B',{type:'bet',amount:100});
  act(state,'C',{type:'call'});
  act(state,'A',{type:'allin'});
  assert.equal(state.turnId,'B');
  assert.equal(state.currentBet,150);
  assert.throws(()=>act(state,'B',{type:'raise',amount:100}),/not been reopened/);
  act(state,'B',{type:'call'});
  act(state,'C',{type:'call'});
  assert.equal(state.phase,'turn');
  assert.equal(state.turnId,'B');
});
