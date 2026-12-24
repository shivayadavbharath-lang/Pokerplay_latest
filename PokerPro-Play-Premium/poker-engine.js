'use strict';

const RANKS = '23456789TJQKA';

function parseCard(card) {
  if (typeof card !== 'string' || !/^(10|[2-9TJQKA])[shdc]$/.test(card)) throw new Error(`Invalid card: ${card}`);
  const rankText = card.slice(0, -1) === '10' ? 'T' : card.slice(0, -1);
  return { rank: RANKS.indexOf(rankText) + 2, suit: card.slice(-1), card };
}

function combinations(items, count) {
  const out = [];
  function visit(start, chosen) {
    if (chosen.length === count) { out.push(chosen); return; }
    for (let i = start; i <= items.length - (count - chosen.length); i++) visit(i + 1, [...chosen, items[i]]);
  }
  visit(0, []);
  return out;
}

function evaluateFive(cards) {
  if (!Array.isArray(cards) || cards.length !== 5) throw new Error('A five-card hand is required.');
  const parsed = cards.map(parseCard);
  if (new Set(parsed.map(c => c.card)).size !== 5) throw new Error('Duplicate cards in hand.');
  const counts = new Map();
  for (const c of parsed) counts.set(c.rank, (counts.get(c.rank) || 0) + 1);
  const groups = [...counts.entries()].sort((a, b) => b[1] - a[1] || b[0] - a[0]);
  const unique = [...counts.keys()].sort((a, b) => b - a);
  let straightHigh = 0;
  if (unique.length === 5) {
    if (unique[0] - unique[4] === 4) straightHigh = unique[0];
    else if (unique.join(',') === '14,5,4,3,2') straightHigh = 5;
  }
  const flush = parsed.every(c => c.suit === parsed[0].suit);
  if (flush && straightHigh) return [8, straightHigh];
  if (groups[0][1] === 4) return [7, groups[0][0], groups[1][0]];
  if (groups[0][1] === 3 && groups[1][1] === 2) return [6, groups[0][0], groups[1][0]];
  if (flush) return [5, ...unique];
  if (straightHigh) return [4, straightHigh];
  if (groups[0][1] === 3) return [3, groups[0][0], ...groups.slice(1).map(g => g[0]).sort((a,b)=>b-a)];
  if (groups[0][1] === 2 && groups[1][1] === 2) return [2, Math.max(groups[0][0], groups[1][0]), Math.min(groups[0][0], groups[1][0]), groups[2][0]];
  if (groups[0][1] === 2) return [1, groups[0][0], ...groups.slice(1).map(g => g[0]).sort((a,b)=>b-a)];
  return [0, ...unique];
}

function compareRankings(a, b) {
  for (let i = 0; i < Math.max(a.length, b.length); i++) {
    const av = a[i] || 0, bv = b[i] || 0;
    if (av !== bv) return av > bv ? 1 : -1;
  }
  return 0;
}

function evaluateHand(variant, holeCards, boardCards) {
  const variantName = String(variant || '').toUpperCase();
  if (!Array.isArray(holeCards) || !Array.isArray(boardCards)) throw new Error('Hole cards and board cards must be arrays.');
  const all = [...holeCards, ...boardCards];
  const parsed = all.map(parseCard);
  if (new Set(parsed.map(c => c.card)).size !== parsed.length) throw new Error('Duplicate cards between hole cards and board.');
  let fiveCardChoices;
  if (variantName === 'TEXAS') {
    if (holeCards.length !== 2 || boardCards.length < 3 || boardCards.length > 5) throw new Error('Texas Hold’em requires 2 hole cards and 3–5 board cards.');
    fiveCardChoices = combinations(all, 5);
  } else if (variantName === 'PLO4' || variantName === 'PLO5') {
    const expected = variantName === 'PLO4' ? 4 : 5;
    if (holeCards.length !== expected || boardCards.length < 3 || boardCards.length > 5) throw new Error(`${variantName} requires exactly ${expected} hole cards and 3–5 board cards.`);
    fiveCardChoices = [];
    for (const hole of combinations(holeCards, 2)) for (const board of combinations(boardCards, 3)) fiveCardChoices.push([...hole, ...board]);
  } else throw new Error(`Unsupported poker variant: ${variant}`);
  let best = null;
  for (const five of fiveCardChoices) {
    const ranking = evaluateFive(five);
    if (!best || compareRankings(ranking, best) > 0) best = ranking;
  }
  return best;
}

function buildSidePots(players) {
  if (!Array.isArray(players) || !players.length) throw new Error('Players are required to build pots.');
  const normalized = players.map(p => ({ ...p, committed: Number(p.committed) || 0 }));
  if (normalized.some(p => p.committed < 0 || !Number.isSafeInteger(p.committed))) throw new Error('Player contributions must be non-negative whole chips.');
  const levels = [...new Set(normalized.map(p => p.committed).filter(v => v > 0))].sort((a, b) => a - b);
  const pots = [], refunds = [];
  let previous = 0;
  for (const level of levels) {
    const contributors = normalized.filter(p => p.committed >= level);
    const amount = (level - previous) * contributors.length;
    if (contributors.length === 1) refunds.push({ playerId: contributors[0].id, amount });
    else {
      let eligible = contributors.filter(p => !p.folded).map(p => p.id);
      if (!eligible.length) eligible = normalized.filter(p => !p.folded).map(p => p.id);
      pots.push({ amount, eligiblePlayerIds: eligible, cap: level });
    }
    previous = level;
  }
  return { pots, refunds };
}

function awardSidePots(players, variant, boardCards, rakePercent = 0) {
  if (!Number.isFinite(rakePercent) || rakePercent < 0 || rakePercent > 100) throw new Error('Invalid rake percentage.');
  const { pots, refunds } = buildSidePots(players);
  const payouts = new Map(players.map(p => [p.id, 0]));
  for (const refund of refunds) payouts.set(refund.playerId, (payouts.get(refund.playerId) || 0) + refund.amount);
  const results = [];
  for (const pot of pots) {
    const eligible = players.filter(p => pot.eligiblePlayerIds.includes(p.id));
    if (!eligible.length) throw new Error('A pot has no eligible winner; hand state is invalid.');
    const ranked = eligible.length === 1 ? [{ player: eligible[0], rank: null }] : eligible.map(p => ({ player: p, rank: evaluateHand(variant, p.cards, boardCards) }));
    let best = ranked[0].rank;
    for (const item of ranked.slice(1)) if (ranked.length > 1 && compareRankings(item.rank, best) > 0) best = item.rank;
    const winners = ranked.length === 1 ? [ranked[0].player] : ranked.filter(item => compareRankings(item.rank, best) === 0).map(item => item.player);
    const rake = Math.floor(pot.amount * rakePercent / 100);
    const distributable = pot.amount - rake;
    const share = Math.floor(distributable / winners.length);
    const remainder = distributable - share * winners.length;
    winners.sort((a, b) => (Number(a.seat) || 0) - (Number(b.seat) || 0));
    winners.forEach((winner, index) => payouts.set(winner.id, payouts.get(winner.id) + share + (index === 0 ? remainder : 0)));
    results.push({ amount: pot.amount, rake, winnerIds: winners.map(p => p.id), eligiblePlayerIds: pot.eligiblePlayerIds, cap: pot.cap });
  }
  return { payouts: Object.fromEntries(payouts), pots: results, refunds };
}

function nextStreet(phase) {
  const order = ['preflop', 'flop', 'turn', 'river', 'showdown'];
  const index = order.indexOf(phase);
  if (index < 0) throw new Error(`Invalid betting phase: ${phase}`);
  return order[Math.min(index + 1, order.length - 1)];
}

function makeDeck() {
  const cards = [];
  for (const suit of ['s', 'h', 'd', 'c']) for (const rank of RANKS) cards.push(rank + suit);
  for (let i = cards.length - 1; i > 0; i--) { const j = Math.floor(Math.random() * (i + 1)); [cards[i], cards[j]] = [cards[j], cards[i]]; }
  return cards;
}
function clockwiseIndex(players, fromIndex, predicate) {
  for (let step = 1; step <= players.length; step++) {
    const index = (fromIndex + step) % players.length;
    if (predicate(players[index])) return index;
  }
  return -1;
}
function livePlayers(state) { return state.players.filter(p => !p.folded && p.status !== 'sittingOut'); }
function canAct(p) { return !p.folded && !p.allIn && p.chips > 0 && p.status !== 'sittingOut'; }
function dealBoard(state, count) { state.deck.pop(); for (let i = 0; i < count; i++) state.board.push(state.deck.pop()); }
function runOut(state) {
  while (state.board.length < 5) {
    const count = state.board.length === 0 ? 3 : 1;
    dealBoard(state, count);
    state.phase = state.board.length === 3 ? 'flop' : state.board.length === 4 ? 'turn' : 'river';
  }
  state.phase = 'showdown'; state.turnId = null; state.pending = [];
}
function advanceBettingStreet(state) {
  if (state.phase === 'river') { state.phase = 'showdown'; state.turnId = null; return; }
  if (state.phase === 'preflop') { dealBoard(state, 3); state.phase = 'flop'; }
  else if (state.phase === 'flop') { dealBoard(state, 1); state.phase = 'turn'; }
  else if (state.phase === 'turn') { dealBoard(state, 1); state.phase = 'river'; }
  state.currentBet = 0; state.minRaise = state.bigBlind;
  for (const p of state.players) { p.roundBet = 0; p.canRaise = true; }
  const actors = state.players.filter(canAct);
  if (actors.length <= 1) { runOut(state); return; }
  state.pending = actors.map(p => p.id);
  const buttonIndex = state.players.findIndex(p => p.id === state.dealerId);
  const first = clockwiseIndex(state.players, buttonIndex, p => state.pending.includes(p.id));
  state.turnId = first < 0 ? null : state.players[first].id;
}
function createHand(players, options = {}) {
  const variant = String(options.variant || 'TEXAS').toUpperCase();
  const holeCount = variant === 'TEXAS' ? 2 : variant === 'PLO4' ? 4 : variant === 'PLO5' ? 5 : 0;
  if (!holeCount) throw new Error(`Unsupported poker variant: ${variant}`);
  const funded = players.filter(p => Number(p.chips) > 0 && p.status !== 'sittingOut');
  if (funded.length < 2) throw new Error('At least two funded players are required.');
  const maxForVariant = Math.min(10, Math.floor((52 - 8) / holeCount));
  if (funded.length > maxForVariant) throw new Error(`${variant} supports at most ${maxForVariant} players with a standard 52-card deck.`);
  const ordered = [...players].sort((a,b) => a.seat - b.seat).map(p => ({ ...p, chips:Number(p.chips)||0, cards:[], committed:0, roundBet:0, folded:false, allIn:false, canRaise:true, status:Number(p.chips)>0 && p.status!=='sittingOut'?'playing':'sittingOut' }));
  const dealerId = options.dealerId || funded[0].id;
  const dealerIndex = ordered.findIndex(p => p.id === dealerId);
  if (dealerIndex < 0) throw new Error('Dealer must be seated.');
  const state = { variant, phase:'preflop', players:ordered, dealerId, board:[], deck:Array.isArray(options.deck)?[...options.deck]:makeDeck(), pot:0, currentBet:0, minRaise:Number(options.bigBlind)||50, smallBlind:Number(options.smallBlind)||25, bigBlind:Number(options.bigBlind)||50, turnId:null, pending:[], handComplete:false, result:null };
  const needed = holeCount * funded.length + 8;
  if (state.deck.length < needed) throw new Error('Not enough cards in deck.');
  for (let n=0;n<holeCount;n++) for (const p of ordered) if (canAct(p)) p.cards.push(state.deck.pop());
  const headsUp = funded.length === 2;
  const smallIndex = headsUp ? dealerIndex : clockwiseIndex(ordered, dealerIndex, canAct);
  const bigIndex = clockwiseIndex(ordered, smallIndex, canAct);
  const post = (p, amount) => { const paid=Math.min(p.chips,amount); p.chips-=paid; p.roundBet+=paid; p.committed+=paid; state.pot+=paid; if(p.chips===0)p.allIn=true; };
  post(ordered[smallIndex], state.smallBlind); post(ordered[bigIndex], state.bigBlind);
  state.currentBet = Math.max(ordered[smallIndex].roundBet, ordered[bigIndex].roundBet);
  state.minRaise = state.bigBlind;
  state.pending = ordered.filter(canAct).map(p=>p.id);
  const first = clockwiseIndex(ordered, bigIndex, p => state.pending.includes(p.id));
  state.turnId = first < 0 ? null : ordered[first].id;
  if (!state.turnId) runOut(state);
  return state;
}
function act(state, playerId, action) {
  if (state.handComplete || !['preflop','flop','turn','river'].includes(state.phase)) throw new Error('No active betting round.');
  if (state.turnId !== playerId) throw new Error('It is not this player’s turn.');
  const p = state.players.find(x=>x.id===playerId);
  if (!p || !canAct(p)) throw new Error('Player cannot act.');
  const type = String(action.type||'').toLowerCase();
  const call = Math.max(0,state.currentBet-p.roundBet);
  const commit = amount => { const paid=Math.min(p.chips,amount); p.chips-=paid; p.roundBet+=paid; p.committed+=paid; state.pot+=paid; if(p.chips===0)p.allIn=true; return paid; };
  if (type==='fold') { p.folded=true; p.status='folded'; }
  else if (type==='check') { if(call>0)throw new Error('Cannot check while facing a bet.'); }
  else if (type==='call') { if(call===0)throw new Error('Nothing to call.'); commit(call); }
  else if (type==='bet' || type==='raise') {
    const raiseBy=Number(action.amount);
    if (!Number.isSafeInteger(raiseBy) || raiseBy<=0) throw new Error('Bet or raise amount must be a positive whole number.');
    if (type==='bet' && state.currentBet!==0) throw new Error('A bet is not allowed while a bet is outstanding; raise instead.');
    if (type==='raise' && call===0) throw new Error('Use bet when no bet is outstanding.');
    if (!p.canRaise) throw new Error('Betting has not been reopened for you after a short all-in.');
    if (raiseBy < state.minRaise) throw new Error(`Minimum raise is ${state.minRaise}.`);
    const maxRaise = state.variant==='TEXAS' ? Infinity : state.pot + call;
    if (raiseBy > maxRaise) throw new Error(`Pot-limit maximum raise is ${maxRaise}.`);
    const toCommit=call+raiseBy;
    if(toCommit>p.chips)throw new Error('Insufficient chips; use all-in for a short raise.');
    commit(toCommit); p.canRaise=false; state.currentBet=p.roundBet; state.minRaise=raiseBy;
    state.players.filter(x=>x.id!==p.id && canAct(x)).forEach(x=>{x.canRaise=true});
    state.pending=state.players.filter(x=>x.id!==p.id && canAct(x)).map(x=>x.id);
  } else if (type==='allin') {
    if(p.chips<=0)throw new Error('No chips remain.');
    const oldBet=state.currentBet, oldMin=state.minRaise;
    if (p.roundBet + p.chips > oldBet && !p.canRaise) throw new Error('Betting has not been reopened for you after a short all-in.');
    const paid=commit(p.chips); p.canRaise=false;
    if(p.roundBet>oldBet){
      const raiseBy=p.roundBet-oldBet; state.currentBet=p.roundBet;
      if(raiseBy>=oldMin){state.minRaise=raiseBy;state.players.filter(x=>x.id!==p.id&&canAct(x)).forEach(x=>{x.canRaise=true});state.pending=state.players.filter(x=>x.id!==p.id&&canAct(x)).map(x=>x.id);}
      else {state.pending=state.players.filter(x=>x.id!==p.id&&canAct(x)&&x.roundBet<state.currentBet).map(x=>x.id);}
    }
    if(paid===0)throw new Error('No chips were committed.');
  } else throw new Error('Unsupported action.');
  if (type==='fold' || type==='check' || type==='call') p.canRaise=false;
  state.pending=state.pending.filter(id=>id!==p.id);
  const remaining=livePlayers(state);
  if(remaining.length===1){state.phase='showdown';state.turnId=null;state.pending=[];return state;}
  if(state.pending.length===0){advanceBettingStreet(state);return state;}
  const currentIndex=state.players.findIndex(x=>x.id===p.id);
  const next=clockwiseIndex(state.players,currentIndex,x=>state.pending.includes(x.id));
  state.turnId=next<0?null:state.players[next].id;
  if(!state.turnId)advanceBettingStreet(state);
  return state;
}
function forceFold(state, playerId) {
  const player = state.players.find(p => p.id === playerId);
  if (!player || player.folded || player.status === 'sittingOut') return state;
  if (state.turnId === playerId) return act(state, playerId, { type: 'fold' });
  player.folded = true; player.status = 'folded';
  state.pending = state.pending.filter(id => id !== playerId);
  if (livePlayers(state).length === 1) { state.phase = 'showdown'; state.turnId = null; state.pending = []; }
  else if (state.pending.length === 0) advanceBettingStreet(state);
  return state;
}

function settleHand(state, rakePercent=0) {
  if(state.handComplete)throw new Error('Hand has already been settled.');
  if(!['showdown'].includes(state.phase))throw new Error('Hand is not ready for showdown.');
  const result=awardSidePots(state.players.map(p=>({...p,committed:p.committed,folded:p.folded})),state.variant,state.board,rakePercent);
  for(const p of state.players)p.chips+=(result.payouts[p.id]||0);
  state.handComplete=true;state.result=result;state.pot=0;state.turnId=null;
  return result;
}

module.exports = { evaluateFive, evaluateHand, compareRankings, buildSidePots, awardSidePots, nextStreet, combinations, createHand, act, forceFold, settleHand };
