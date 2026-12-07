// Loaded with `node --require` into the zeus CLI. Appends every websocket event of the
// Developer Bridge relay to the file in WSLOG, one line each: ISO time, event, payload.
// The relay URL is logged without its query string. The log stays on this computer.
// RELAY_HOST and RELAY_IP: connect to this address of the relay (see open_room() in bridge.py).
const Module = require('module');
const fs = require('fs');

if (process.env.RELAY_IP) {
  const dns = require('dns');
  const lookup = dns.lookup;
  dns.lookup = function (host, options, cb) {
    if (host !== process.env.RELAY_HOST) return lookup.apply(this, arguments);
    const done = typeof options === 'function' ? options : cb;
    const ip = process.env.RELAY_IP;
    if (options && options.all) return process.nextTick(done, null, [{ address: ip, family: 4 }]);
    return process.nextTick(done, null, ip, 4);
  };
}

const load = Module._load;
Module._load = function (request) {
  const mod = load.apply(this, arguments);
  if (request === 'ws' && mod && mod.prototype && !mod.__wslog) {
    mod.__wslog = true;
    const emit = mod.prototype.emit;
    mod.prototype.emit = function (ev, ...args) {
      if (process.env.WSLOG && ['open', 'message', 'close', 'error'].includes(ev)) {
        let data = '';
        if (ev === 'message') data = String(args[0]);
        if (ev === 'open') data = String(this.url).replace(/\?.*/, '');
        if (ev === 'error') data = String(args[0] && args[0].message);
        fs.appendFileSync(process.env.WSLOG, `${new Date().toISOString()}\t${ev}\t${data}\n`);
      }
      return emit.call(this, ev, ...args);
    };
  }
  return mod;
};
