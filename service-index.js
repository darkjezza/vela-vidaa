'use strict';
/* services/vela_host — jsservice wrapper for /APPS/vela-host/vela-host.js.
 * Registered in serviceList.json by the vela-dev ipk postinst with
 * autoStart+keepAlive, so the phoenix service manager owns boot start and
 * restart, the same mechanism re_sshd rides. Requiring the server module
 * inside start() keeps a require-time crash inside the service lifecycle. */
const { BaseService } = require(globalThis.PHOENIX_LIB + '/baseService.js');

class VelaHost extends BaseService {
  constructor(name, dest) { super(name, dest); }
  start() { require('/APPS/vela-host/vela-host.js').start(); }
  stop() { try { require('/APPS/vela-host/vela-host.js').stop(); } catch (e) {} }
}
module.exports = VelaHost;
