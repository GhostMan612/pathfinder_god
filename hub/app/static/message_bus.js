// ============================================================
// As Above, So Below. As Within, So Without.
// The Future Dictates the Past and the Past is Always Present.
// ============================================================
// MessageBus — origin-checked postMessage transport for the stage page.
//
// Port of the *protocol* in the Owlbear Rodeo SDK (MIT, Copyright (c)
// Owlbear Rodeo), `owlbear-sdk/src/messages/MessageBus.ts`: an extension
// (or plugin panel) talks to its host only through `window.postMessage`
// with a strict origin check, an `PFG_READY` handshake carrying a `ref`,
// and nonce-suffixed async request/response with a 5 s timeout, so
// concurrent calls to the same endpoint stay distinguishable. Listeners
// are removed when a call settles, so a slow host cannot leak handlers.
//
// This is Pathfinder's own code — no SDK code was pasted. The message
// ids are Pathfinder's own (`PFG_*`, not `OBR_*`); the one deliberate
// deviation from the SDK is that a timed-out call also removes its
// listeners (the SDK leaves them registered until a late response
// arrives). The MIT license text for the ported protocol follows:
//
//     MIT License
//
//     Copyright (c) Owlbear Rodeo
//
//     Permission is hereby granted, free of charge, to any person obtaining a
//     copy of this software and associated documentation files (the
//     "Software"), to deal in the Software without restriction, including
//     without limitation the rights to use, copy, modify, merge, publish,
//     distribute, sublicense, and/or sell copies of the Software, and to
//     permit persons to whom the Software is furnished to do so, subject to
//     the following conditions:
//
//     The above copyright notice and this permission notice shall be included
//     in all copies or substantial portions of the Software.
//
//     THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND,
//     EXPRESS OR IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF
//     MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT.
//     IN NO EVENT SHALL THE AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY
//     CLAIM, DAMAGES OR OTHER LIABILITY, WHETHER IN AN ACTION OF CONTRACT,
//     TORT OR OTHERWISE, ARISING FROM, OUT OF OR IN CONNECTION WITH THE
//     SOFTWARE OR THE USE OR OTHER DEALINGS IN THE SOFTWARE.
//
// Today the stage page is a top-level page, not an embedded panel, so no
// host handshake arrives and the bus sits dormant (`ready === false`):
// `send`/`sendAsync` throw until a host embeds the page and answers with
// `PFG_READY`. The bus is still the local event hub for scene updates —
// `stage.js` registers its scene handlers through it, so the WebSocket
// frames and (later) plugin postMessages flow through one dispatcher.
// The plugin host itself is a follow-up, not this file.

export const MESSAGE_BUS_TIMEOUT_MS = 5000;

function newNonce() {
  if (typeof crypto !== 'undefined' && typeof crypto.randomUUID === 'function') {
    return `_${crypto.randomUUID()}`;
  }
  return `_${Date.now().toString(36)}-${Math.floor(Math.random() * 0xffffffff).toString(36)}`;
}

export class MessageBus {
  constructor(targetOrigin) {
    this.targetOrigin = targetOrigin;
    this.ready = false;
    this.userId = null;
    this.ref = null;
    this.listeners = new Map();
    this.handleMessage = (event) => {
      // Strict origin check: a message from anywhere else is not ours,
      // even when it is well-formed.
      if (event.origin !== this.targetOrigin) return;
      const message = event.data;
      if (!message || typeof message !== 'object' || typeof message.id !== 'string') return;
      if (message.id === 'PFG_READY') {
        this.ready = true;
        const data = message.data || {};
        this.ref = typeof data.ref === 'string' ? data.ref : null;
        this.userId = typeof data.userId === 'string' ? data.userId : null;
      }
      this.emit(message.id, message.data);
    };
    window.addEventListener('message', this.handleMessage);
  }

  destroy() {
    window.removeEventListener('message', this.handleMessage);
    this.listeners.clear();
  }

  on(id, handler) {
    if (!this.listeners.has(id)) this.listeners.set(id, new Set());
    this.listeners.get(id).add(handler);
    return () => this.off(id, handler);
  }

  off(id, handler) {
    const set = this.listeners.get(id);
    if (!set) return;
    set.delete(handler);
    if (set.size === 0) this.listeners.delete(id);
  }

  emit(id, data) {
    const set = this.listeners.get(id);
    if (!set) return;
    for (const handler of [...set]) handler(data);
  }

  send(id, data, nonce) {
    if (!this.ref) {
      throw new Error('Unable to send message: not ready');
    }
    window.parent?.postMessage(
      { id, data, ref: this.ref, nonce },
      this.targetOrigin,
    );
  }

  // A nonce is appended to the response event id so concurrent calls to
  // the same endpoint are distinguishable: a call to `PFG_SCENE_GET`
  // with nonce `_abc` is answered by `PFG_SCENE_GET_RESPONSE_abc` (or
  // `PFG_SCENE_GET_ERROR_abc`). The race rejects after `timeout` ms;
  // listeners are removed on every settle path, including timeout.
  sendAsync(id, data, timeout = MESSAGE_BUS_TIMEOUT_MS) {
    const nonce = newNonce();
    this.send(id, data, nonce);
    return Promise.race([
      new Promise((resolve, reject) => {
        const responseId = `${id}_RESPONSE${nonce}`;
        const errorId = `${id}_ERROR${nonce}`;
        const cleanup = () => {
          this.off(responseId, onResponse);
          this.off(errorId, onError);
          window.clearTimeout(timer);
        };
        const onResponse = (value) => { cleanup(); resolve(value); };
        const onError = (error) => { cleanup(); reject(error); };
        const timer = timeout > 0
          ? window.setTimeout(() => {
              cleanup();
              reject(new Error(`Message ${id} took longer than ${timeout}ms to get a result`));
            }, timeout)
          : null;
        this.on(responseId, onResponse);
        this.on(errorId, onError);
      }),
    ]);
  }
}

// ── Scene patch application ──────────────────────────────────────────
// Mirrors hub/app/agents/scene_sync.py apply_patch for the wire form:
// patches are [{path: [...keys/indices], op: 'set'|'delete', value?}].
// Returns a new scene object; the input is untouched. A patch whose path
// does not resolve throws, and the caller must leave the scene as-is
// (stage.js logs and keeps the last good scene). `set` at a list index
// equal to the length appends; `delete` removes the key / element.

export function applyScenePatch(scene, patches) {
  if (!scene || typeof scene !== 'object' || Array.isArray(scene)) {
    throw new Error('applyScenePatch expects a scene object');
  }
  const next = JSON.parse(JSON.stringify(scene));
  for (const patch of patches || []) {
    if (!patch || typeof patch !== 'object' || !Array.isArray(patch.path)) {
      throw new Error(`invalid scene patch: ${JSON.stringify(patch)}`);
    }
    if (patch.path.length === 0) {
      if (patch.op !== 'set' || !patch.value || typeof patch.value !== 'object' || Array.isArray(patch.value)) {
        throw new Error('cannot apply a root scene patch that is not a set of an object');
      }
      return JSON.parse(JSON.stringify(patch.value));
    }
    let parent = next;
    for (const step of patch.path.slice(0, -1)) {
      if (Array.isArray(parent)) {
        if (typeof step !== 'number' || step < 0 || step >= parent.length) {
          throw new Error(`unknown scene patch path: ${JSON.stringify(patch.path)}`);
        }
      } else if (parent && typeof parent === 'object') {
        if (!(step in parent)) {
          throw new Error(`unknown scene patch path: ${JSON.stringify(patch.path)}`);
        }
      } else {
        throw new Error(`unknown scene patch path: ${JSON.stringify(patch.path)}`);
      }
      parent = parent[step];
    }
    const last = patch.path[patch.path.length - 1];
    if (Array.isArray(parent)) {
      if (typeof last !== 'number') {
        throw new Error(`list patch index must be a number, got ${JSON.stringify(last)}`);
      }
      if (patch.op === 'set') {
        if (last < 0 || last > parent.length) {
          throw new Error(`unknown scene patch path: ${JSON.stringify(patch.path)}`);
        }
        if (last === parent.length) parent.push(JSON.parse(JSON.stringify(patch.value)));
        else parent[last] = JSON.parse(JSON.stringify(patch.value));
      } else if (patch.op === 'delete') {
        if (last < 0 || last >= parent.length) {
          throw new Error(`unknown scene patch path: ${JSON.stringify(patch.path)}`);
        }
        parent.splice(last, 1);
      } else {
        throw new Error(`unknown scene patch op: ${JSON.stringify(patch.op)}`);
      }
    } else if (parent && typeof parent === 'object') {
      if (patch.op === 'set') {
        parent[last] = JSON.parse(JSON.stringify(patch.value));
      } else if (patch.op === 'delete') {
        if (!(last in parent)) {
          throw new Error(`unknown scene patch path: ${JSON.stringify(patch.path)}`);
        }
        delete parent[last];
      } else {
        throw new Error(`unknown scene patch op: ${JSON.stringify(patch.op)}`);
      }
    } else {
      throw new Error(`unknown scene patch path: ${JSON.stringify(patch.path)}`);
    }
  }
  return next;
}
