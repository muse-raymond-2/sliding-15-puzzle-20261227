// Sliding 15-Puzzle Blitz: optimal solver.
// IDA* with Manhattan distance + linear-conflict heuristic.
// Row/column pattern tables (4 tiles packed in 16 bits, built lazily)
// give each line's heuristic contribution in one lookup; a move only
// changes 3 of the 8 lines, so candidate heuristics cost 3 lookups.
// No dependencies, no allocations in the search loop.
import * as fs from "node:fs";

// ---------- heuristic tables (lazy) ----------
// rowTable[r][pattern]: Manhattan sum of the 4 tiles in row r
//   + 2 * (linear conflicts within row r)
// colTable[c][pattern]: 2 * (linear conflicts within column c)
// pattern packs 4 tile values (0..15) into 16 bits, first cell highest.
// Entries are computed on first encounter and cached (-1 = unknown), so
// startup is ~zero and only patterns actually visited are ever built.
const rowTable: Int16Array[] = [
  new Int16Array(65536).fill(-1),
  new Int16Array(65536).fill(-1),
  new Int16Array(65536).fill(-1),
  new Int16Array(65536).fill(-1),
];
const colTable: Int16Array[] = [
  new Int16Array(65536).fill(-1),
  new Int16Array(65536).fill(-1),
  new Int16Array(65536).fill(-1),
  new Int16Array(65536).fill(-1),
];

// 2 * inversion count among the first gn values (goal lines of in-line tiles)
function conflictCost(g0: number, g1: number, g2: number, g3: number, gn: number): number {
  let inv = 0;
  if (gn > 1) {
    if (g0 > g1) inv++;
    if (gn > 2) {
      if (g0 > g2) inv++;
      if (g1 > g2) inv++;
      if (gn > 3) {
        if (g0 > g3) inv++;
        if (g1 > g3) inv++;
        if (g2 > g3) inv++;
      }
    }
  }
  return 2 * inv;
}

function computeRow(r: number, p: number): number {
  let md = 0;
  let g0 = -1, g1 = -1, g2 = -1, g3 = -1, gn = 0;
  for (let cell = 0; cell < 4; cell++) {
    const t = (p >> (12 - cell * 4)) & 15;
    if (t === 0) continue;
    const gr = (t - 1) >> 2;
    const gc = (t - 1) & 3;
    md += Math.abs(gr - r) + Math.abs(gc - cell);
    if (gr === r) {
      if (gn === 0) g0 = gc; else if (gn === 1) g1 = gc;
      else if (gn === 2) g2 = gc; else g3 = gc;
      gn++;
    }
  }
  const v = md + conflictCost(g0, g1, g2, g3, gn);
  rowTable[r][p] = v;
  return v;
}

function computeCol(c: number, p: number): number {
  let g0 = -1, g1 = -1, g2 = -1, g3 = -1, gn = 0;
  for (let cell = 0; cell < 4; cell++) {
    const t = (p >> (12 - cell * 4)) & 15;
    if (t === 0 || ((t - 1) & 3) !== c) continue;
    const v = (t - 1) >> 2;
    if (gn === 0) g0 = v; else if (gn === 1) g1 = v;
    else if (gn === 2) g2 = v; else g3 = v;
    gn++;
  }
  const v = conflictCost(g0, g1, g2, g3, gn);
  colTable[c][p] = v;
  return v;
}

function rowVal(r: number, p: number): number {
  const v = rowTable[r][p];
  return v < 0 ? computeRow(r, p) : v;
}

function colVal(c: number, p: number): number {
  const v = colTable[c][p];
  return v < 0 ? computeCol(c, p) : v;
}

// ---------- solver ----------
const board = new Int8Array(16);
const rowC = new Int16Array(4); // current row contributions
const colC = new Int16Array(4); // current column contributions
// per-depth candidate scratch (up to 4 moves per depth)
const movePos = new Int8Array(256 * 4);
const moveH = new Int16Array(256 * 4);
const moveA = new Int16Array(256 * 4); // new contribution of affected line 1
const moveB = new Int16Array(256 * 4); // ... line 2
const moveC = new Int16Array(256 * 4); // ... line 3
let answer = 0;

function rowPattern(r: number): number {
  const b = board;
  const o = r * 4;
  return (b[o] << 12) | (b[o + 1] << 8) | (b[o + 2] << 4) | b[o + 3];
}

function colPattern(c: number): number {
  const b = board;
  return (b[c] << 12) | (b[c + 4] << 8) | (b[c + 8] << 4) | b[c + 12];
}

function initContrib(): number {
  let sum = 0;
  for (let r = 0; r < 4; r++) {
    rowC[r] = rowVal(r, rowPattern(r));
    colC[r] = colVal(r, colPattern(r));
    sum += rowC[r] + colC[r];
  }
  return sum;
}

// Returns -1 when found (answer set), else the minimum f that exceeded bound.
function search(g: number, bound: number, blank: number, prevBlank: number, h: number): number {
  if (h === 0) {
    answer = g;
    return -1;
  }
  const b = board;
  const slot = g * 4;
  let n = 0;
  const row = blank >> 2;
  const col = blank & 3;
  // Generate candidate moves ordered by resulting heuristic (ascending).
  // A horizontal move changes row `row` and columns col/nbCol; a vertical
  // move changes column `col` and rows row/nbRow. Only those 3 lines are
  // re-evaluated; the rest of h carries over.
  for (let dir = 0; dir < 4; dir++) {
    let nb: number;
    if (dir === 0) { if (row === 0) continue; nb = blank - 4; }
    else if (dir === 1) { if (row === 3) continue; nb = blank + 4; }
    else if (dir === 2) { if (col === 0) continue; nb = blank - 1; }
    else { if (col === 3) continue; nb = blank + 1; }
    if (nb === prevBlank) continue;
    const tile = b[nb];
    b[blank] = tile;
    b[nb] = 0;
    let na: number, nbv: number, ncv: number, h2: number;
    if (dir >= 2) {
      const nc = nb & 3;
      na = rowVal(row, rowPattern(row));
      nbv = colVal(col, colPattern(col));
      ncv = colVal(nc, colPattern(nc));
      h2 = h - rowC[row] - colC[col] - colC[nc] + na + nbv + ncv;
    } else {
      const nr = nb >> 2;
      na = colVal(col, colPattern(col));
      nbv = rowVal(row, rowPattern(row));
      ncv = rowVal(nr, rowPattern(nr));
      h2 = h - colC[col] - rowC[row] - rowC[nr] + na + nbv + ncv;
    }
    b[nb] = tile;
    b[blank] = 0;
    // insertion into sorted order (n <= 3)
    let i = n;
    while (i > 0 && moveH[slot + i - 1] > h2) {
      movePos[slot + i] = movePos[slot + i - 1];
      moveH[slot + i] = moveH[slot + i - 1];
      moveA[slot + i] = moveA[slot + i - 1];
      moveB[slot + i] = moveB[slot + i - 1];
      moveC[slot + i] = moveC[slot + i - 1];
      i--;
    }
    movePos[slot + i] = nb;
    moveH[slot + i] = h2;
    moveA[slot + i] = na;
    moveB[slot + i] = nbv;
    moveC[slot + i] = ncv;
    n++;
  }
  let minNext = 1 << 30;
  for (let i = 0; i < n; i++) {
    const nb = movePos[slot + i];
    const h2 = moveH[slot + i];
    const f = g + 1 + h2;
    if (f > bound) {
      if (f < minNext) minNext = f;
      continue;
    }
    const na = moveA[slot + i];
    const nbv = moveB[slot + i];
    const ncv = moveC[slot + i];
    const tile = b[nb];
    b[blank] = tile;
    b[nb] = 0;
    let t: number;
    if ((nb & 3) !== col) {
      // horizontal: lines are row `row`, col `col`, col `nc`
      const nc = nb & 3;
      const oa = rowC[row], ob = colC[col], oc = colC[nc];
      rowC[row] = na; colC[col] = nbv; colC[nc] = ncv;
      t = search(g + 1, bound, nb, blank, h2);
      rowC[row] = oa; colC[col] = ob; colC[nc] = oc;
    } else {
      // vertical: lines are col `col`, row `row`, row `nr`
      const nr = nb >> 2;
      const oa = colC[col], ob = rowC[row], oc = rowC[nr];
      colC[col] = na; rowC[row] = nbv; rowC[nr] = ncv;
      t = search(g + 1, bound, nb, blank, h2);
      colC[col] = oa; rowC[row] = ob; rowC[nr] = oc;
    }
    b[nb] = tile;
    b[blank] = 0;
    if (t === -1) return -1;
    if (t < minNext) minNext = t;
  }
  return minNext;
}

function solvable(): boolean {
  let inv = 0;
  let blankRowFromBottom = 0;
  for (let i = 0; i < 16; i++) {
    const v = board[i];
    if (v === 0) {
      blankRowFromBottom = 4 - (i >> 2);
      continue;
    }
    for (let j = i + 1; j < 16; j++) {
      if (board[j] !== 0 && board[j] < v) inv++;
    }
  }
  return (inv + blankRowFromBottom) % 2 === 1;
}

function solveOne(cells: number[]): number {
  let blank = -1;
  for (let i = 0; i < 16; i++) {
    board[i] = cells[i];
    if (cells[i] === 0) blank = i;
  }
  if (blank < 0) return -1;
  const h = initContrib();
  if (h === 0) return 0;
  if (!solvable()) return -1;
  let bound = h;
  for (;;) {
    const t = search(0, bound, blank, -1, h);
    if (t === -1) return answer;
    bound = t;
  }
}

// ---------- input parsing ----------
function parseBoards(text: string): number[][] {
  const ints = (text.match(/-?\d+/g) || []).map(Number);
  const boards: number[][] = [];
  if (ints.length === 0) return boards;
  if (ints.length === 17 && ints[0] === 4) {
    boards.push(ints.slice(1));
  } else if (ints.length % 16 === 0) {
    for (let i = 0; i < ints.length; i += 16) boards.push(ints.slice(i, i + 16));
  } else if (ints.length > 1 && ints.length === 1 + ints[0] * 16) {
    for (let k = 0; k < ints[0]; k++) {
      boards.push(ints.slice(1 + k * 16, 1 + (k + 1) * 16));
    }
  } else if (ints.length > 16) {
    // last resort: take floor(len/16) boards from the end
    const start = ints.length % 16;
    for (let i = start; i + 16 <= ints.length; i += 16) {
      boards.push(ints.slice(i, i + 16));
    }
  }
  return boards;
}

function runText(text: string): string {
  const boards = parseBoards(text);
  let out = "";
  for (const b of boards) out += solveOne(b) + "\n";
  return out;
}

// ---------- I/O: grader file mode first, stdin fallback ----------
function main(): void {
  const envIn = process.env.MAKEFUN_INPUT_DIR;
  const envOut = process.env.MAKEFUN_OUTPUT_DIR;
  let inputDir: string | null = null;
  let outputDir: string | null = null;
  if (envIn && envOut) {
    inputDir = envIn;
    outputDir = envOut;
  } else if (fs.existsSync("/input")) {
    try {
      const files = fs.readdirSync("/input").filter((f) => f.endsWith(".in"));
      if (files.length > 0) {
        inputDir = "/input";
        outputDir = "/output";
      }
    } catch {
      // fall through to stdin
    }
  }
  if (inputDir !== null && outputDir !== null) {
    fs.mkdirSync(outputDir, { recursive: true });
    const files = fs
      .readdirSync(inputDir)
      .filter((f) => f.endsWith(".in"))
      .sort();
    for (const f of files) {
      const text = fs.readFileSync(inputDir + "/" + f, "utf8");
      const outName = f.slice(0, -3) + ".out";
      fs.writeFileSync(outputDir + "/" + outName, runText(text));
    }
    return;
  }
  const text = fs.readFileSync(0, "utf8");
  process.stdout.write(runText(text));
}

main();
