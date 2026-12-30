const assert = require('node:assert/strict');
const { spawn } = require('node:child_process');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const net = require('node:net');
const { test } = require('node:test');
const { io } = require('socket.io-client');

const appRoot = path.resolve(__dirname, '..');
const engineDir = path.join(appRoot, 'poker-engine');
const API_KEY = 'pokerkit-e2e-test-secret';
const MASTER_PHONE = '+15550000001';

function delay(ms) {
  return new Promise(resolve => setTimeout(resolve, ms));
}

async function freePort() {
  return new Promise((resolve, reject) => {
    const server = net.createServer();
    server.once('error', reject);
    server.listen(0, '127.0.0.1', () => {
      const port = server.address().port;
      server.close(error => error ? reject(error) : resolve(port));
    });
  });
}

async function waitForJson(url, predicate, child, timeoutMs = 30000) {
  const deadline = Date.now() + timeoutMs;
  let lastError = 'service did not become ready';
  while (Date.now() < deadline) {
    if (child && child.exitCode !== null) {
      throw new Error('Service exited before readiness (code ' + child.exitCode + ')');
    }
    try {
      const response = await fetch(url);
      const data = await response.json();
      if (response.ok && predicate(data)) return data;
      lastError = JSON.stringify(data);
    } catch (error) {
      lastError = error.message;
    }
    await delay(200);
  }
  throw new Error('Timed out waiting for ' + url + ': ' + lastError);
}

function waitForEvent(socket, eventName, predicate = () => true, timeoutMs = 10000) {
  return new Promise((resolve, reject) => {
    const timer = setTimeout(() => {
      socket.off(eventName, handler);
      reject(new Error('Timed out waiting for Socket.IO event ' + eventName));
    }, timeoutMs);
    const handler = value => {
      if (!predicate(value)) return;
      clearTimeout(timer);
      socket.off(eventName, handler);
      resolve(value);
    };
    socket.on(eventName, handler);
  });
}

async function authenticate(baseUrl, phone, role) {
  const requested = await fetch(baseUrl + '/api/auth/request-otp', {
    method: 'POST',
    headers: { 'content-type': 'application/json' },
    body: JSON.stringify({ phone, role }),
  });
  const pending = await requested.json();
  assert.equal(requested.status, 200, JSON.stringify(pending));
  assert.ok(pending.temporaryOtp, 'test environment should return a temporary OTP');

  const verified = await fetch(baseUrl + '/api/auth/verify-otp', {
    method: 'POST',
    headers: { 'content-type': 'application/json' },
    body: JSON.stringify({ phone, role, otp: pending.temporaryOtp }),
  });
  const result = await verified.json();
  assert.equal(verified.status, 200, JSON.stringify(result));
  assert.ok(result.accessToken);
  return result.accessToken;
}

async function connectSocket(baseUrl, accessToken) {
  const socket = io(baseUrl, {
    auth: { accessToken },
    transports: ['websocket'],
    reconnection: false,
    timeout: 10000,
  });
  await new Promise((resolve, reject) => {
    socket.once('connect', resolve);
    socket.once('connect_error', reject);
  });
  return socket;
}

function startEngine(port) {
  return spawn(process.env.PYTHON_BIN || 'python', [
    '-m', 'uvicorn', 'main:app', '--host', '127.0.0.1', '--port', String(port),
  ], {
    cwd: engineDir,
    env: { ...process.env, PORT: String(port), POKERKIT_API_KEY: API_KEY },
    stdio: 'ignore',
  });
}

async function stopProcess(child) {
  if (!child || child.exitCode !== null) return;
  await new Promise(resolve => {
    child.once('exit', resolve);
    child.kill('SIGTERM');
  });
}

function createNodeSandbox() {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'pokerkit-node-e2e-'));
  fs.copyFileSync(path.join(appRoot, 'server.js'), path.join(dir, 'server.js'));
  fs.copyFileSync(path.join(appRoot, 'pokerkit-client.js'), path.join(dir, 'pokerkit-client.js'));
  fs.cpSync(path.join(appRoot, 'public'), path.join(dir, 'public'), { recursive: true });
  fs.symlinkSync(path.join(appRoot, 'node_modules'), path.join(dir, 'node_modules'), 'dir');
  return dir;
}

async function playVariant(baseUrl, ownerToken, variant, index, restartEngine, restartNode, sandbox, getNodeLogs) {
  const ownerPhone = MASTER_PHONE;
  const playerPhone = '98765432' + String(index + 2).padStart(2, '0');
  const playerToken = await authenticate(baseUrl, playerPhone, 'player');
  // Mirror the real first-login flow: a player must save a permanent nickname
  // before the server will accept a table join.
  const nickname = 'E2EPlayer' + (index + 1);
  const profileResponse = await fetch(baseUrl + '/api/auth/nickname', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', Authorization: 'Bearer ' + playerToken },
    body: JSON.stringify({ nickname }),
  });
  const savedProfile = await profileResponse.json();
  assert.equal(profileResponse.status, 200, 'test player profile should be saved before joining: ' + JSON.stringify(savedProfile));
  const meResponse = await fetch(baseUrl + '/api/auth/me', {
    headers: { Authorization: 'Bearer ' + playerToken },
  });
  const me = await meResponse.json();
  assert.equal(meResponse.status, 200, 'test player profile should be readable before joining');
  assert.equal(me.user.nickname, nickname, 'saved player nickname should be loaded into the authenticated session');
  // A player entering the same Indian number with +91 must recover the existing profile.
  const countryCodeToken = await authenticate(baseUrl, '+91' + playerPhone, 'player');
  const aliasMeResponse = await fetch(baseUrl + '/api/auth/me', {
    headers: { Authorization: 'Bearer ' + countryCodeToken },
  });
  assert.equal(aliasMeResponse.status, 200, 'country-code login should restore the existing profile');
  const aliasMe = await aliasMeResponse.json();
  assert.equal(aliasMe.user.nickname, nickname, 'country-code login must not ask for a second nickname');

  const creditResponse = await fetch(baseUrl + '/api/wallet/credit', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', Authorization: 'Bearer ' + ownerToken },
    body: JSON.stringify({ phone: playerPhone, amount: 10000 }),
  });
  assert.equal(creditResponse.status, 200, 'test player wallet should be funded before joining');

  let ownerSocket = await connectSocket(baseUrl, ownerToken);
  let playerSocket = await connectSocket(baseUrl, playerToken);
  const errors = [];
  ownerSocket.on('app:error', error => errors.push(String(error)));
  playerSocket.on('app:error', error => errors.push(String(error)));

  try {
    const ownerSessionPromise = waitForEvent(ownerSocket, 'session:token', data => data.role === 'owner');
    ownerSocket.emit('club:create', {
      name: 'E2E Owner',
      clubName: 'PokerKit ' + variant + ' E2E',
      startChips: 1000,
      gameMode: variant,
    });
    const ownerSession = await ownerSessionPromise;

    const playerSessionPromise = waitForEvent(playerSocket, 'session:token', data => data.role === 'player');
    playerSocket.emit('club:join', { code: ownerSession.code, amount: 10000 });
    let playerSession;
    try {
      playerSession = await playerSessionPromise;
    } catch (error) {
      throw new Error(
        error.message +
        '; playerProfile=' + JSON.stringify(me.user) +
        '; socketErrors=' + errors.join(' | ') +
        '; nodeLogs=' + getNodeLogs()
      );
    }

    const firstStatePromise = waitForEvent(
      ownerSocket,
      'table:state',
      state => state.phase === 'preflop' && Boolean(state.turnId),
      15000,
    );
    ownerSocket.emit('chips:topup', { playerId: playerSession.playerId, amount: 1000 });
    let state = await firstStatePromise;
    const initialStacks = new Map(state.players.map(player => [player.id, Number(player.chips || 0)]));
    // The preflop state is emitted after blinds are posted, so include the live pot
    // when checking conservation against the captured player stacks.
    const initialPot = Number(state.pot || 0);

    let actions = 0;
    while (state.phase !== 'showdown' && actions < 20) {
      const previous = state;
      const nextStatePromise = waitForEvent(
        ownerSocket,
        'table:state',
        next => next.phase === 'showdown' || next.phase !== previous.phase || next.turnId !== previous.turnId,
        10000,
      );
      const actor = state.turnId === ownerSession.playerId ? ownerSocket : playerSocket;
      assert.ok(
        state.turnId === ownerSession.playerId || state.turnId === playerSession.playerId,
        'unexpected actor ID in table state',
      );
      const actorPlayer = state.players.find(player => player.id === state.turnId);
      assert.ok(actorPlayer, 'current actor must exist in the table state');
      const actionType = Number(actorPlayer.bet) < Number(state.currentBet) ? 'call' : 'check';
      actor.emit('action', { type: actionType });
      try {
        state = await nextStatePromise;
      } catch (error) {
        throw new Error(error.message + '; socketErrors=' + errors.join(' | ') + '; lastState=' + JSON.stringify(state));
      }
      actions += 1;

      if (restartEngine && actions === 1) {
        await restartEngine();
        if (index === 0 && restartNode) {
          const resumed = await restartNode({
            ownerSocket,
            playerSocket,
            ownerToken,
            playerToken,
            ownerSession,
            playerSession,
          });
          ownerSocket = resumed.ownerSocket;
          playerSocket = resumed.playerSocket;
          state = resumed.state;
          ownerSocket.on('app:error', error => errors.push(String(error)));
          playerSocket.on('app:error', error => errors.push(String(error)));
        }
      }
    }

    assert.equal(state.phase, 'showdown', 'hand did not reach showdown for ' + variant + '; errors=' + errors.join('; '));
    assert.equal(state.community.length, 5, 'complete five-card board expected for ' + variant);
    assert.equal(state.pot, 0);
    assert.equal(
      state.players.reduce((sum, player) => sum + Number(player.chips || 0), 0),
      [...initialStacks.values()].reduce((sum, chips) => sum + chips, 0) + initialPot,
      'showdown must conserve all chips when the 5% rake rounds down to zero',
    );
    assert.ok(
      state.players.some(player => Number(player.chips || 0) > initialStacks.get(player.id)),
      'at least one winning player must receive chips from the completed pot',
    );
    const persistedText = fs.readFileSync(path.join(sandbox, 'data.json'), 'utf8');
    assert.ok(persistedText.trim().length > 0, 'data.json should not be empty; nodeLogs=' + getNodeLogs());
    const persistedRooms = JSON.parse(persistedText);
    const persistedRoom = persistedRooms.find(room => room.code === ownerSession.code);
    assert.ok(persistedRoom, 'completed room should be persisted');
    assert.equal(persistedRoom.phase, 'showdown');
    assert.ok(persistedRoom.nextHandAt, 'next-hand countdown should persist');
    assert.equal(Object.prototype.hasOwnProperty.call(persistedRoom, 'nextHandTimer'), false, 'runtime timer must not be serialized');

    // Let the automatic next-hand timer start hand 2, then complete it too.
    // This verifies the owner report returns every completed hand for one table,
    // not merely the most recent engine game.
    const secondHandPromise = waitForEvent(
      ownerSocket,
      'table:state',
      next => next.phase === 'preflop' && next.handNumber === 2,
      15000,
    );
    state = await secondHandPromise;
    let secondHandActions = 0;
    while (state.phase !== 'showdown' && secondHandActions < 20) {
      const previous = state;
      const nextStatePromise = waitForEvent(
        ownerSocket,
        'table:state',
        next => next.phase === 'showdown' || next.phase !== previous.phase || next.turnId !== previous.turnId,
        10000,
      );
      const actor = state.turnId === ownerSession.playerId ? ownerSocket : playerSocket;
      const actorPlayer = state.players.find(player => player.id === state.turnId);
      assert.ok(actorPlayer, 'second-hand actor must exist in the table state');
      actor.emit('action', {
        type: Number(actorPlayer.bet) < Number(state.currentBet) ? 'call' : 'check',
      });
      state = await nextStatePromise;
      secondHandActions += 1;
    }
    assert.equal(state.phase, 'showdown', 'second hand did not reach showdown for ' + variant);
    assert.equal(state.handNumber, 2);

    const rakePromise = waitForEvent(ownerSocket, 'rake:report:data', data => data.entries.length === 2);
    ownerSocket.emit('rake:report');
    const rake = await rakePromise;
    assert.equal(rake.source, 'postgres', 'owner rake report must be read from PostgreSQL, not room memory or local JSON');
    assert.deepEqual(rake.entries.map(entry => entry.hand), [1, 2], 'owner report must include each completed hand in order');
    assert.ok(rake.entries.every(entry => entry.variant === variant));
    assert.ok(rake.entries.every(entry => Number.isFinite(entry.pot) && Number.isFinite(entry.rake)));
    assert.equal(rake.total, rake.entries.reduce((sum, entry) => sum + entry.rake, 0));

    const closePromise = waitForEvent(ownerSocket, 'table:closed:report', report => report.code === ownerSession.code);
    ownerSocket.emit('club:close');
    const report = await closePromise;
    assert.equal(report.totalRake, rake.total);
    assert.equal(report.rakeLedger.length, 2, 'closed-table report must include every persisted completed hand');
    assert.deepEqual(report.rakeLedger.map(entry => entry.hand), [1, 2]);
    assert.equal(report.rakeLedger[0].variant, variant);
    assert.equal(report.rakeLedger[1].variant, variant);
  } finally {
    ownerSocket.disconnect();
    playerSocket.disconnect();
  }
}

test('PokerKit drives live Socket.IO hands for Texas, PLO4 and PLO5 and survives engine restart', { timeout: 180000 }, async t => {
  assert.ok(process.env.DATABASE_URL, 'DATABASE_URL is required for the durable integration test');

  const enginePort = await freePort();
  const nodePort = await freePort();
  const engineUrl = 'http://127.0.0.1:' + enginePort;
  const nodeUrl = 'http://127.0.0.1:' + nodePort;
  const sandbox = createNodeSandbox();
  let engine = startEngine(enginePort);
  let nodeServer;
  let nodeLogs = '';
  const startNodeServer = () => {
    const child = spawn('node', ['server.js'], {
      cwd: sandbox,
      env: {
        ...process.env,
        PORT: String(nodePort),
        NODE_ENV: 'test',
        MASTER_OWNER_PHONE: MASTER_PHONE,
        POKERKIT_ENGINE_URL: engineUrl,
        POKERKIT_API_KEY: API_KEY,
        POKERKIT_ENABLED: 'true',
      },
      stdio: ['ignore', 'pipe', 'pipe'],
    });
    child.stdout.on('data', data => { nodeLogs += data.toString(); });
    child.stderr.on('data', data => { nodeLogs += data.toString(); });
    return child;
  };

  t.after(async () => {
    await stopProcess(nodeServer);
    await stopProcess(engine);
    fs.rmSync(sandbox, { recursive: true, force: true });
  });

  await waitForJson(engineUrl + '/health', data => data.ok && data.persistence === 'postgres', engine);
  nodeServer = startNodeServer();
  await waitForJson(
    nodeUrl + '/api/engine/status',
    data => data.connected && data.enabled && data.apiKeyConfigured,
    nodeServer,
  );

  const ownerToken = await authenticate(nodeUrl, MASTER_PHONE, 'owner');
  let restartCount = 0;
  const restartEngine = async () => {
    await stopProcess(engine);
    engine = startEngine(enginePort);
    await waitForJson(engineUrl + '/health', data => data.ok && data.persistence === 'postgres', engine);
    restartCount += 1;
  };
  const restartNode = async context => {
    await new Promise(resolve => {
      nodeServer.once('exit', resolve);
      nodeServer.kill('SIGKILL');
    });
    nodeServer = startNodeServer();
    await waitForJson(
      nodeUrl + '/api/engine/status',
      data => data.connected && data.enabled && data.apiKeyConfigured,
      nodeServer,
    );
    const ownerSocket = await connectSocket(nodeUrl, context.ownerToken);
    const playerSocket = await connectSocket(nodeUrl, context.playerToken);
    const ownerSessionPromise = waitForEvent(ownerSocket, 'session:token', data => data.role === 'owner');
    const ownerStatePromise = waitForEvent(ownerSocket, 'table:state', state => state.code === context.ownerSession.code);
    ownerSocket.emit('session:resume', { code: context.ownerSession.code, token: context.ownerSession.token });
    await ownerSessionPromise;
    const playerSessionPromise = waitForEvent(playerSocket, 'session:token', data => data.role === 'player');
    playerSocket.emit('session:resume', { code: context.playerSession.code, token: context.playerSession.token });
    await playerSessionPromise;
    return { ownerSocket, playerSocket, state: await ownerStatePromise };
  };

  for (const [index, variant] of ['TEXAS', 'PLO4', 'PLO5'].entries()) {
    await playVariant(nodeUrl, ownerToken, variant, index, restartEngine, restartNode, sandbox, () => nodeLogs.slice(-5000));
  }
  assert.equal(restartCount, 3, 'engine should have been restarted during each live hand');
});
