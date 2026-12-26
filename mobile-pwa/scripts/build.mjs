import fs from "node:fs";
import path from "node:path";
import zlib from "node:zlib";

const ROOT = process.cwd();
const DIST = path.join(ROOT, "dist");
const LIB_DIR = path.join(DIST, "lib");
const ICON_DIR = path.join(DIST, "icons");

function findFile(dir, predicate) {
  if (!fs.existsSync(dir)) return null;
  for (const entry of fs.readdirSync(dir, { withFileTypes: true })) {
    const full = path.join(dir, entry.name);
    if (entry.isFile() && predicate(entry.name, full)) return full;
  }
  for (const entry of fs.readdirSync(dir, { withFileTypes: true })) {
    const full = path.join(dir, entry.name);
    if (entry.isDirectory()) {
      const hit = findFile(full, predicate);
      if (hit) return hit;
    }
  }
  return null;
}

const CRC_TABLE = new Uint32Array(256);
for (let n = 0; n < 256; n++) {
  let c = n;
  for (let k = 0; k < 8; k++) c = (c & 1) ? (0xedb88320 ^ (c >>> 1)) : (c >>> 1);
  CRC_TABLE[n] = c >>> 0;
}
function crc32(buf) {
  let c = 0xffffffff;
  for (let i = 0; i < buf.length; i++) c = CRC_TABLE[(c ^ buf[i]) & 0xff] ^ (c >>> 8);
  return (c ^ 0xffffffff) >>> 0;
}
function pngChunk(type, data) {
  const len = Buffer.alloc(4);
  len.writeUInt32BE(data.length, 0);
  const typeBuf = Buffer.from(type, "ascii");
  const crcBuf = Buffer.alloc(4);
  crcBuf.writeUInt32BE(crc32(Buffer.concat([typeBuf, data])), 0);
  return Buffer.concat([len, typeBuf, data, crcBuf]);
}
function generateChessPng(size) {
  const raw = Buffer.alloc(size * (1 + size * 4));
  for (let y = 0; y < size; y++) {
    const rowStart = y * (1 + size * 4);
    raw[rowStart] = 0;
    const ny = y / size;
    for (let x = 0; x < size; x++) {
      const nx = x / size;
      let r = 22, g = 21, b = 18;
      const inFrame = nx > 0.08 && nx < 0.92 && ny > 0.08 && ny < 0.92;
      const onBorder = inFrame && (nx < 0.115 || nx > 0.885 || ny < 0.115 || ny > 0.885);
      if (onBorder) {
        r = 129; g = 182; b = 76;
      } else if (inFrame) {
        const checker = ((nx > 0.5) !== (ny > 0.5));
        r = checker ? 44 : 58;
        g = checker ? 43 : 72;
        b = checker ? 38 : 42;
      }
      const isBase = ny >= 0.74 && ny <= 0.82 && nx >= 0.24 && nx <= 0.76;
      const isCollar = ny >= 0.67 && ny < 0.74 && nx >= 0.30 && nx <= 0.70;
      const isBody = ny >= 0.38 && ny < 0.67 && nx >= 0.34 && nx <= 0.66;
      const isHead = ny >= 0.28 && ny < 0.38 && nx >= 0.27 && nx <= 0.73;
      const isBattlement = ny >= 0.19 && ny < 0.28 && (
        (nx >= 0.27 && nx <= 0.38) ||
        (nx >= 0.445 && nx <= 0.555) ||
        (nx >= 0.62 && nx <= 0.73)
      );
      if (isCollar) {
        r = 129; g = 182; b = 76;
      } else if (isBase || isBody || isHead || isBattlement) {
        r = 244; g = 242; b = 235;
      }
      const p = rowStart + 1 + x * 4;
      raw[p] = r; raw[p + 1] = g; raw[p + 2] = b; raw[p + 3] = 255;
    }
  }
  const ihdr = Buffer.alloc(13);
  ihdr.writeUInt32BE(size, 0);
  ihdr.writeUInt32BE(size, 4);
  ihdr[8] = 8; ihdr[9] = 6; ihdr[10] = 0; ihdr[11] = 0; ihdr[12] = 0;
  return Buffer.concat([
    Buffer.from([137, 80, 78, 71, 13, 10, 26, 10]),
    pngChunk("IHDR", ihdr),
    pngChunk("IDAT", zlib.deflateSync(raw, { level: 9 })),
    pngChunk("IEND", Buffer.alloc(0)),
  ]);
}

fs.rmSync(DIST, { recursive: true, force: true });
fs.mkdirSync(LIB_DIR, { recursive: true });
fs.mkdirSync(ICON_DIR, { recursive: true });

fs.copyFileSync(path.join(ROOT, "index.html"), path.join(DIST, "index.html"));
fs.copyFileSync(path.join(ROOT, "manifest.webmanifest"), path.join(DIST, "manifest.webmanifest"));

for (const [name, sz] of [["icon-192.png", 192], ["icon-512.png", 512], ["apple-touch-icon.png", 180]]) {
  fs.writeFileSync(path.join(ICON_DIR, name), generateChessPng(sz));
}

const chessDir = path.join(ROOT, "node_modules", "chess.js");
const chessSrc =
  [path.join(chessDir, "dist", "esm", "chess.js"), path.join(chessDir, "dist", "chess.js")].find((p) => fs.existsSync(p)) ||
  findFile(path.join(chessDir, "dist"), (n) => n === "chess.js");
if (!chessSrc) throw new Error("ESM chess.js tidak ditemukan di node_modules/chess.js");
fs.copyFileSync(chessSrc, path.join(LIB_DIR, "chess.js"));

const sfDir = path.join(ROOT, "node_modules", "stockfish");
const sfJsSrc =
  findFile(path.join(sfDir, "bin"), (n) => /^stockfish.*lite-single\.js$/i.test(n)) ||
  findFile(path.join(sfDir, "src"), (n) => /^stockfish.*lite-single\.js$/i.test(n)) ||
  findFile(sfDir, (n) => /^stockfish.*lite-single\.js$/i.test(n));
if (!sfJsSrc) throw new Error("File stockfish-*-lite-single.js tidak ditemukan!");

const sfJsName = path.basename(sfJsSrc);
const sfWasmName = sfJsName.replace(/\.js$/i, ".wasm");
const sfWasmSrc = path.join(path.dirname(sfJsSrc), sfWasmName);
if (!fs.existsSync(sfWasmSrc)) throw new Error(`File WASM ${sfWasmName} tidak ditemukan!`);

fs.copyFileSync(sfJsSrc, path.join(LIB_DIR, sfJsName));
fs.copyFileSync(sfWasmSrc, path.join(LIB_DIR, sfWasmName));

fs.writeFileSync(
  path.join(LIB_DIR, "engine-manifest.json"),
  JSON.stringify({ worker: `./lib/${sfJsName}`, wasm: `./lib/${sfWasmName}`, name: sfJsName.replace(/\.js$/i, "") }, null, 2)
);

const buildId = (process.env.GITHUB_SHA || Date.now().toString(36)).slice(0, 10);
const precache = [
  "./",
  "./index.html",
  "./manifest.webmanifest",
  "./lib/chess.js",
  "./lib/engine-manifest.json",
  `./lib/${sfJsName}`,
  `./lib/${sfWasmName}`,
  "./icons/icon-192.png",
  "./icons/icon-512.png",
  "./icons/apple-touch-icon.png"
];

const swTpl = fs.readFileSync(path.join(ROOT, "sw.js"), "utf-8");
fs.writeFileSync(
  path.join(DIST, "sw.js"),
  swTpl
    .replace("__CACHE_VERSION__", `catur-pro-${buildId}`)
    .replace("__PRECACHE_JSON__", JSON.stringify(precache, null, 2))
);
fs.writeFileSync(path.join(DIST, ".nojekyll"), "");
console.log(`[OK] Build selesai: dist/lib/${sfJsName} + ${sfWasmName} + PWA icons`);
