/* Permission-only Web Serial probe for the Phantom 3's verified CDC USB ID. */
(function (root) {
  'use strict';
  const vendor = 0xfff0, product = 0x0008;
  function describe(port) {
    const {usbVendorId, usbProductId} = port.getInfo();
    if (usbVendorId !== vendor || usbProductId !== product) return null;
    const hex = n => n.toString(16).padStart(4,'0');
    return hex(usbVendorId) + ':' + hex(usbProductId);
  }
  async function request(serial) {
    if (!serial || typeof serial.requestPort !== 'function') return {status:'unsupported'};
    try {
      const port = await serial.requestPort({filters:[{usbVendorId:vendor,usbProductId:product}]});
      const usbId = describe(port);
      return usbId ? {status:'granted',usbId} : {status:'wrong-device'};
    } catch (e) {
      if (e?.name === 'NotFoundError' || e?.name === 'AbortError') return {status:'not-selected'};
      if (e?.name === 'SecurityError' || e?.name === 'NotAllowedError') return {status:'denied'};
      return {status:'error'};
    }
  }
  async function existing(serial) {
    if (!serial || typeof serial.getPorts !== 'function') return {status:'unsupported'};
    try {
      const usbId = (await serial.getPorts()).map(describe).find(Boolean);
      return usbId ? {status:'granted',usbId} : {status:'not-selected'};
    } catch (e) {
      if (e?.name === 'SecurityError' || e?.name === 'NotAllowedError') return {status:'denied'};
      return {status:'error'};
    }
  }
  root.AtlasSerial = {request,existing};
})(globalThis);
