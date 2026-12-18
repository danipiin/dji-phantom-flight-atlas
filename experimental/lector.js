/* Experimental read-only DAT parsing. No device commands or network requests. */
(function (root) {
  'use strict';
  const DETECT = /^FLY([0-9]{1,8})\.DAT$/i;
  const RAD = Math.PI / 180;
  const MAX_RECORD = 256;
  function newestFirst(sources) {
    return Array.from(sources).filter(f => DETECT.test(f.name))
      .sort((a,b) => Number(DETECT.exec(b.name)[1]) - Number(DETECT.exec(a.name)[1])
        || a.name.localeCompare(b.name));
  }
  function parseBlock(bytes, ownedLength) {
    const view = new DataView(bytes.buffer, bytes.byteOffset, bytes.byteLength);
    const matches = [];
    // The overlap after ownedLength completes packets crossing block boundaries.
    for (let i = 0; i < ownedLength && i + 54 < bytes.length;) {
      const j = bytes.indexOf(0x55, i);
      if (j < 0 || j >= ownedLength || j + 54 >= bytes.length) break;
      i = j + 1;
      const n = bytes[j + 1];
      if (n < 54 || j + n >= bytes.length || bytes[j + n] !== 0x55 ||
          bytes[j + 3] !== 0x2a || bytes[j + 4] !== 0x0c) continue;
      const ticks = view.getUint32(j + 6, true);
      if (ticks > 600 * 86400) continue;
      const payload = new Uint8Array(44);
      for (let k = 0; k < payload.length; k++) payload[k] = bytes[j + 10 + k] ^ (ticks & 255);
      const d = new DataView(payload.buffer);
      const lon = d.getFloat64(0, true), lat = d.getFloat64(8, true);
      const motor = d.getInt16(42, true) / 10;
      if (!Number.isFinite(lon) || !Number.isFinite(lat) || Math.abs(lat) > Math.PI / 2 ||
          Math.abs(lon) > Math.PI || Math.abs(lon) + Math.abs(lat) < 1e-7 || motor < 0) continue;
      matches.push({ ticks, t: ticks / 600, lat: lat / RAD, lon: lon / RAD, alt: d.getInt16(16,true) / 10, motor });
    }
    return matches.reverse();
  }
  async function* reverseDAT(file, { blockSize = 1024 * 1024, cancelled = () => false } = {}) {
    if (!Number.isSafeInteger(blockSize) || blockSize < 256) throw new RangeError('Tamaño de bloque no válido');
    let end = file.size, last = Infinity, bucket = Infinity;
    while (end > 0 && !cancelled()) {
      const start = Math.max(0, end - blockSize);
      const bytes = new Uint8Array(await file.slice(start, Math.min(file.size, end + MAX_RECORD)).arrayBuffer());
      if (cancelled()) return;
      const samples = [];
      for (const point of parseBlock(bytes, end - start)) {
        if (point.ticks >= last) continue;
        last = point.ticks;
        const second = Math.floor(point.t);
        if (second < bucket) { samples.push(point); bucket = second; }
      }
      yield { samples, consumed: file.size - start };
      end = start;
    }
  }
  function trajectories(records) {
    const paths = [];
    let points = [], names = [], last = null;
    function flush() {
      if (points.length > 2) {
        const duration = points[0].t - points.at(-1).t;
        let evidence = false;
        const first = points[0];
        for (const p of points) {
          if (Math.abs(p.alt) > 1.2 || Math.abs(first.lat-p.lat) + Math.abs(first.lon-p.lon) > 0.00014) {
            evidence = true; break;
          }
        }
        if (duration >= 2 && evidence) paths.push({ id: names[0]+'-'+Math.round(first.t), names, duration, points: points.slice().reverse() });
      }
      points = []; names = [];
    }
    for (const record of records) {
      for (const p of record.points) {
        if (last) {
          const dt = last.t - p.t;
          const dm = last.motor - p.motor;
          if (dt <= 0 || dt > 3.5 || dm < 0 || Math.abs(dt-dm) > 0.8) flush();
          if (dt > 0.7 && dt <= 3.5 && dm < 0.25 && dm >= 0) {
            flush(); last = p; continue;
          }
        }
        if (names.at(-1) !== record.name) names.push(record.name);
        points.push(p); last = p;
      }
    }
    flush();
    return paths;
  }
  root.AtlasDAT = { newestFirst, reverseDAT, trajectories };
})(globalThis);
