function canAct(player) {
  return !player.folded && !player.allIn && player.chips > 0 && player.status !== 'sittingOut';
}

function roundComplete(room) {
  const eligible = room.players.filter(canAct);
  return eligible.length === 0 || eligible.every(player => player.acted === true && player.bet === room.currentBet);
}

function nextActorIndex(players, fromIndex, currentBet) {
  for (let step = 1; step <= players.length; step++) {
    const index = (fromIndex + step) % players.length;
    const player = players[index];
    if (canAct(player) && (!player.acted || player.bet < currentBet)) return index;
  }
  return -1;
}

function markAction(players, actor, type, allInRaise, minRaise) {
  actor.acted = true;
  const reopens = type === 'bet' || type === 'raise' ||
    (type === 'allin' && allInRaise >= minRaise && allInRaise > 0);
  if (reopens) {
    for (const player of players) {
      if (player.id !== actor.id && canAct(player)) player.acted = false;
    }
  }
}

module.exports = { canAct, roundComplete, nextActorIndex, markAction };
