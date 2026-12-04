'use strict';

const zlib = require('node:zlib');

// Minimal zero-dependency RGBA -> PNG encoder for a crisp cross-platform tray icon.
function crc32(buf) {
  let c = 0xffffffff;
  for (let i = 0; i < buf.length; i++) {
    c ^= buf[i];
    for (let k = 0; k < 8; k++) {
      c = (c >>> 1) ^ (0xedb88320 & -(c & 1));
    }
  }
  return (c ^ 0xffffffff) >>> 0;
}

function pngChunk(type, data) {
  const typeBuf = Buffer.from(type, 'ascii');
  const lenBuf = Buffer.alloc(4);
  lenBuf.writeUInt32BE(data.length, 0);
  const crcBuf = Buffer.alloc(4);
  crcBuf.writeUInt32BE(crc32(Buffer.concat([typeBuf, data])), 0);
  return Buffer.concat([lenBuf, typeBuf, data, crcBuf]);
}

function encodePng(width, height, rgba) {
  const sig = Buffer.from([137, 80, 78, 71, 13, 10, 26, 10]);
  const ihdr = Buffer.alloc(13);
  ihdr.writeUInt32BE(width, 0);
  ihdr.writeUInt32BE(height, 4);
  ihdr[8] = 8; // bit depth
  ihdr[9] = 6; // RGBA
  ihdr[10] = 0;
  ihdr[11] = 0;
  ihdr[12] = 0;

  const stride = width * 4;
  const raw = Buffer.alloc((stride + 1) * height);
  for (let y = 0; y < height; y++) {
    raw[y * (stride + 1)] = 0;
    rgba.copy(raw, y * (stride + 1) + 1, y * stride, (y + 1) * stride);
  }
  const compressed = zlib.deflateSync(raw);
  return Buffer.concat([
    sig,
    pngChunk('IHDR', ihdr),
    pngChunk('IDAT', compressed),
    pngChunk('IEND', Buffer.alloc(0)),
  ]);
}

function distToSegment(px, py, x1, y1, x2, y2) {
  const dx = x2 - x1;
  const dy = y2 - y1;
  const lenSq = dx * dx + dy * dy || 1;
  const t = Math.max(0, Math.min(1, ((px - x1) * dx + (py - y1) * dy) / lenSq));
  const cx = x1 + t * dx;
  const cy = y1 + t * dy;
  return Math.hypot(px - cx, py - cy);
}

function createTrayIconPng(size = 32) {
  const rgba = Buffer.alloc(size * size * 4);
  const cx = (size - 1) / 2;
  const cy = (size - 1) / 2;
  const half = size * 0.42;
  const cornerR = size * 0.24;

  const setBlend = (x, y, r, g, b, a) => {
    if (a <= 0) return;
    const idx = (y * size + x) * 4;
    const sa = Math.min(1, a);
    const da = rgba[idx + 3] / 255;
    const outA = sa + da * (1 - sa);
    if (outA <= 0) return;
    rgba[idx] = Math.round((r * sa + rgba[idx] * da * (1 - sa)) / outA);
    rgba[idx + 1] = Math.round((g * sa + rgba[idx + 1] * da * (1 - sa)) / outA);
    rgba[idx + 2] = Math.round((b * sa + rgba[idx + 2] * da * (1 - sa)) / outA);
    rgba[idx + 3] = Math.round(outA * 255);
  };

  for (let y = 0; y < size; y++) {
    for (let x = 0; x < size; x++) {
      // Signed distance to rounded square
      const qx = Math.abs(x - cx) - (half - cornerR);
      const qy = Math.abs(y - cy) - (half - cornerR);
      const sdf = Math.hypot(Math.max(qx, 0), Math.max(qy, 0)) + Math.min(Math.max(qx, qy), 0) - cornerR;

      if (sdf < 1.2) {
        const fillCov = Math.max(0, Math.min(1, 0.5 - sdf));
        const t = (x + y) / (size * 2);
        setBlend(x, y, Math.round(22 - 10 * t), Math.round(33 - 14 * t), Math.round(56 - 22 * t), fillCov);

        // Cyan rim border
        const rimDist = Math.abs(sdf + 0.8);
        if (rimDist < 1.3) {
          setBlend(x, y, 56, 189, 248, Math.max(0, 1 - rimDist / 1.3) * 0.92);
        }
      }

      // Glowing arc ring
      const dx = x - cx;
      const dy = y - cy;
      const dist = Math.hypot(dx, dy);
      const ringR = size * 0.26;
      const angle = (Math.atan2(dy, dx) * 180) / Math.PI; // -180..180, -90 is 12 o'clock
      const normAngle = (angle + 450) % 360; // 0..360 clockwise from 12 o'clock
      if (normAngle <= 265) {
        const ringErr = Math.abs(dist - ringR);
        const halfThick = size * 0.048;
        if (ringErr < halfThick + 1.0) {
          const cov = Math.max(0, Math.min(1, halfThick + 0.6 - ringErr));
          const mix = normAngle / 265;
          setBlend(x, y, Math.round(125 + 4 * mix), Math.round(211 - 71 * mix), Math.round(252 - 4 * mix), cov);
        }
      }

      // Crisp clock hands (12:00 and ~4:00)
      const h1 = distToSegment(x, y, cx, cy, cx, cy - size * 0.14);
      const h2 = distToSegment(x, y, cx, cy, cx + size * 0.11, cy + size * 0.05);
      const handDist = Math.min(h1, h2);
      const handHalf = size * 0.04;
      if (handDist < handHalf + 0.9) {
        const cov = Math.max(0, Math.min(1, handHalf + 0.5 - handDist));
        setBlend(x, y, 248, 250, 252, cov);
      }
    }
  }

  return encodePng(size, size, rgba);
}

module.exports = { createTrayIconPng };
