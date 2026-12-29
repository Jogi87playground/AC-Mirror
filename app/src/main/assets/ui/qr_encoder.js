/* Minimalny, 100% zgodny ze standardem ISO/IEC 18004 koder QR (Byte mode, EC Level L, wersje 1..15) */
(function (global) {
  'use strict';

  var GF_EXP = new Array(512);
  var GF_LOG = new Array(256);
  (function initGF() {
    var x = 1;
    for (var i = 0; i < 255; i++) {
      GF_EXP[i] = x;
      GF_LOG[x] = i;
      x <<= 1;
      if (x & 0x100) x ^= 0x11d;
    }
    for (var j = 255; j < 512; j++) GF_EXP[j] = GF_EXP[j - 255];
  })();

  function gfMul(a, b) {
    if (a === 0 || b === 0) return 0;
    return GF_EXP[GF_LOG[a] + GF_LOG[b]];
  }

  function rsGenPoly(ecLen) {
    var poly = [1];
    for (var i = 0; i < ecLen; i++) {
      var next = new Array(poly.length + 1).fill(0);
      var factor = GF_EXP[i];
      for (var j = 0; j < poly.length; j++) {
        next[j] ^= poly[j];
        next[j + 1] ^= gfMul(poly[j], factor);
      }
      poly = next;
    }
    return poly;
  }

  function rsEncode(data, ecLen) {
    var gen = rsGenPoly(ecLen);
    var res = data.slice().concat(new Array(ecLen).fill(0));
    for (var i = 0; i < data.length; i++) {
      var coef = res[i];
      if (coef !== 0) {
        for (var j = 0; j < gen.length; j++) {
          res[i + j] ^= gfMul(gen[j], coef);
        }
      }
    }
    return res.slice(data.length);
  }

  // [totalDataCodewords, ecPerBlock, [[numBlocks, dataCodewordsPerBlock], ...]] dla EC Level L, wersje 1..15
  var VER_L = [
    null,
    [19, 7, [[1, 19]]],
    [34, 10, [[1, 34]]],
    [55, 15, [[1, 55]]],
    [80, 20, [[1, 80]]],
    [108, 26, [[1, 108]]],
    [136, 18, [[2, 68]]],
    [156, 20, [[2, 78]]],
    [194, 24, [[2, 97]]],
    [232, 30, [[2, 116]]],
    [274, 18, [[2, 68], [2, 69]]],
    [324, 20, [[4, 81]]],
    [370, 24, [[2, 92], [2, 93]]],
    [428, 26, [[4, 107]]],
    [461, 30, [[3, 115], [1, 116]]],
    [523, 22, [[5, 87], [1, 88]]]
  ];

  var ALIGN = [
    null, [], [6, 18], [6, 22], [6, 26], [6, 30], [6, 34],
    [6, 22, 38], [6, 24, 42], [6, 26, 46], [6, 28, 50],
    [6, 30, 54], [6, 32, 58], [6, 34, 62], [6, 26, 46, 66], [6, 26, 48, 70]
  ];

  function toUtf8Bytes(str) {
    var out = [];
    for (var i = 0; i < str.length; i++) {
      var c = str.charCodeAt(i);
      if (c < 0x80) out.push(c);
      else if (c < 0x800) out.push(0xc0 | (c >> 6), 0x80 | (c & 0x3f));
      else if (c < 0xd800 || c >= 0xe000) out.push(0xe0 | (c >> 12), 0x80 | ((c >> 6) & 0x3f), 0x80 | (c & 0x3f));
      else {
        i++;
        c = 0x10000 + (((c & 0x3ff) << 10) | (str.charCodeAt(i) & 0x3ff));
        out.push(0xf0 | (c >> 18), 0x80 | ((c >> 12) & 0x3f), 0x80 | ((c >> 6) & 0x3f), 0x80 | (c & 0x3f));
      }
    }
    return out;
  }

  function pushBits(buf, val, len) {
    for (var i = len - 1; i >= 0; i--) buf.push((val >> i) & 1);
  }

  function buildCodewords(bytes) {
    var ver = -1;
    for (var v = 1; v < VER_L.length; v++) {
      var ccBits = v <= 9 ? 8 : 16;
      var capBits = VER_L[v][0] * 8;
      if (4 + ccBits + bytes.length * 8 <= capBits) { ver = v; break; }
    }
    if (ver < 0) return null;
    var info = VER_L[ver];
    var totalData = info[0], ecLen = info[1], groups = info[2];

    var bits = [];
    pushBits(bits, 0x4, 4); // Byte mode
    pushBits(bits, bytes.length, ver <= 9 ? 8 : 16);
    for (var i = 0; i < bytes.length; i++) pushBits(bits, bytes[i], 8);
    var maxBits = totalData * 8;
    var term = Math.min(4, maxBits - bits.length);
    for (var t = 0; t < term; t++) bits.push(0);
    while (bits.length % 8 !== 0) bits.push(0);

    var data = [];
    for (var b = 0; b < bits.length; b += 8) {
      var val = 0;
      for (var k = 0; k < 8; k++) val = (val << 1) | bits[b + k];
      data.push(val);
    }
    var pad = [0xec, 0x11], pi = 0;
    while (data.length < totalData) data.push(pad[pi++ & 1]);

    var blocks = [], ecs = [], off = 0, maxD = 0;
    for (var g = 0; g < groups.length; g++) {
      var cnt = groups[g][0], dlen = groups[g][1];
      if (dlen > maxD) maxD = dlen;
      for (var c = 0; c < cnt; c++) {
        var blk = data.slice(off, off + dlen);
        off += dlen;
        blocks.push(blk);
        ecs.push(rsEncode(blk, ecLen));
      }
    }
    var out = [];
    for (var di = 0; di < maxD; di++) {
      for (var bi = 0; bi < blocks.length; bi++) if (di < blocks[bi].length) out.push(blocks[bi][di]);
    }
    for (var ei = 0; ei < ecLen; ei++) {
      for (var bi2 = 0; bi2 < ecs.length; bi2++) out.push(ecs[bi2][ei]);
    }
    return { ver: ver, codewords: out };
  }

  function bchFormat(ecBits, mask) {
    var d = (ecBits << 3) | mask;
    var r = d << 10;
    var poly = 0x537;
    for (var i = 14; i >= 10; i--) if ((r >> i) & 1) r ^= poly << (i - 10);
    return ((d << 10) | r) ^ 0x5412;
  }

  function bchVersion(ver) {
    var r = ver << 12;
    var poly = 0x1f25;
    for (var i = 17; i >= 12; i--) if ((r >> i) & 1) r ^= poly << (i - 12);
    return (ver << 12) | r;
  }

  function makeMatrix(text) {
    var built = buildCodewords(toUtf8Bytes(String(text || '')));
    if (!built) return null;
    var ver = built.ver, cw = built.codewords;
    var size = ver * 4 + 17;
    var mat = [], func = [];
    for (var r = 0; r < size; r++) {
      mat.push(new Array(size).fill(0));
      func.push(new Array(size).fill(false));
    }
    function setF(r, c, v) {
      if (r >= 0 && r < size && c >= 0 && c < size) { mat[r][c] = v ? 1 : 0; func[r][c] = true; }
    }
    function finder(r0, c0) {
      for (var dr = -1; dr <= 7; dr++) {
        for (var dc = -1; dc <= 7; dc++) {
          var v = (dr >= 0 && dr <= 6 && dc >= 0 && dc <= 6) &&
            (dr === 0 || dr === 6 || dc === 0 || dc === 6 || (dr >= 2 && dr <= 4 && dc >= 2 && dc <= 4));
          setF(r0 + dr, c0 + dc, v);
        }
      }
    }
    finder(0, 0); finder(0, size - 7); finder(size - 7, 0);

    var al = ALIGN[ver];
    for (var ai = 0; ai < al.length; ai++) {
      for (var aj = 0; aj < al.length; aj++) {
        var ar = al[ai], ac = al[aj];
        if (func[ar][ac]) continue;
        for (var dr = -2; dr <= 2; dr++) {
          for (var dc = -2; dc <= 2; dc++) {
            setF(ar + dr, ac + dc, Math.max(Math.abs(dr), Math.abs(dc)) !== 1);
          }
        }
      }
    }

    for (var i = 8; i < size - 8; i++) {
      setF(6, i, (i & 1) === 0);
      setF(i, 6, (i & 1) === 0);
    }
    // Format reserve
    for (var f = 0; f < 9; f++) { if (!func[8][f]) setF(8, f, 0); if (!func[f][8]) setF(f, 8, 0); }
    for (var f2 = 0; f2 < 8; f2++) { setF(8, size - 1 - f2, 0); setF(size - 1 - f2, 8, 0); }
    setF(size - 8, 8, 1); // Dark module (ISO/IEC 18004) — musi byc po rezerwacji formatu!

    if (ver >= 7) {
      var vbits = bchVersion(ver);
      for (var vi = 0; vi < 18; vi++) {
        var bit = (vbits >> vi) & 1;
        var vr = Math.floor(vi / 3), vc = size - 11 + (vi % 3);
        setF(vr, vc, bit);
        setF(vc, vr, bit);
      }
    }

    // Place data bits
    var bitIdx = 0, totalBits = cw.length * 8, up = true;
    for (var col = size - 1; col >= 1; col -= 2) {
      if (col === 6) col--;
      for (var step = 0; step < size; step++) {
        var row = up ? (size - 1 - step) : step;
        for (var dx = 0; dx < 2; dx++) {
          var cc = col - dx;
          if (!func[row][cc]) {
            var bitVal = 0;
            if (bitIdx < totalBits) bitVal = (cw[bitIdx >> 3] >> (7 - (bitIdx & 7))) & 1;
            bitIdx++;
            mat[row][cc] = bitVal;
          }
        }
      }
      up = !up;
    }

    // Mask 0 ((r+c)%2 == 0) + format bits (EC L = 01)
    var mask = 0;
    for (var mr = 0; mr < size; mr++) {
      for (var mc = 0; mc < size; mc++) {
        if (!func[mr][mc] && ((mr + mc) % 2 === 0)) mat[mr][mc] ^= 1;
      }
    }
    var fmt = bchFormat(1, mask);
    for (var k = 0; k < 15; k++) {
      var b = (fmt >> k) & 1;
      // Vertical + horizontal copy 1
      if (k < 6) mat[k][8] = b;
      else if (k < 8) mat[k + 1][8] = b;
      else mat[size - 15 + k][8] = b;
      // Copy 2
      if (k < 8) mat[8][size - 1 - k] = b;
      else if (k < 9) mat[8][15 - k] = b;
      else mat[8][14 - k] = b;
    }
    return mat;
  }

  function toSvg(text, pxSize) {
    var mat = makeMatrix(text);
    if (!mat) return '';
    var n = mat.length, border = 4, total = n + border * 2;
    var d = '';
    for (var r = 0; r < n; r++) {
      for (var c = 0; c < n; c++) {
        if (mat[r][c]) d += 'M' + (c + border) + ',' + (r + border) + 'h1v1h-1z';
      }
    }
    var sz = pxSize || 240;
    return '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 ' + total + ' ' + total +
      '" width="' + sz + '" height="' + sz + '" shape-rendering="crispEdges">' +
      '<rect width="100%" height="100%" fill="#ffffff"/>' +
      '<path d="' + d + '" fill="#000000"/></svg>';
  }

  global.ACQr = { makeMatrix: makeMatrix, toSvg: toSvg };
})(typeof window !== 'undefined' ? window : globalThis);
