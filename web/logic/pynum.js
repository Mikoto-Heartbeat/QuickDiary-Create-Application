// Python と同じ数の扱い（丸め・余り）。Mac 版と色やせりふを一致させるために使う。

// Python の float % float（結果は割る数と同じ符号）
export function pyMod(a, b) {
  let r = a % b;
  if (r !== 0 && (r < 0) !== (b < 0)) r += b;
  return r === 0 ? 0 : r;
}

// Python の f"{x:.{digits}f}"（ちょうど半分のときは偶数側に丸める）。0以上の数用。
export function pyFixed(x, digits) {
  const rounded = x.toFixed(digits);
  const exact = x.toFixed(100);
  const point = exact.indexOf(".");
  const rest = exact.slice(point + 1 + digits);
  const isTie = rest[0] === "5" && /^0*$/.test(rest.slice(1));
  if (!isTie) return rounded;
  const truncated = exact.slice(0, digits === 0 ? point : point + 1 + digits);
  const lastDigit = Number(truncated[truncated.length - 1]);
  return lastDigit % 2 === 0 ? truncated : rounded;
}

// Python の round(x)（整数へ。ちょうど半分は偶数側）
export function pyRound(x) {
  return Number(pyFixed(x, 0));
}

const DEG_TO_RAD = Math.PI / 180;
const RAD_TO_DEG = 180 / Math.PI;
export const radians = (x) => x * DEG_TO_RAD;
export const degrees = (x) => x * RAD_TO_DEG;
