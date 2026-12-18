/**
 * Pure geometry and coherence helpers for the Six Reservoirs panel (0.58.0).
 * Computes an instantaneous phase estimate from each reservoir's fill trajectory
 * (centered value + finite-difference velocity -> atan2 phase) and returns the
 * Kuramoto order parameter R in [0, 1].
 */

export const SIX_RESERVOIR_COLORS = [
  '#91baff', // R0 steel blue
  '#7fc8a9', // R1 seafoam
  '#e8d27a', // R2 warm sand
  '#c79bd8', // R3 soft violet
  '#e5a57e', // R4 muted apricot
  '#8bd4e3', // R5 pale cyan
] as const;

export const SIX_RESERVOIR_TEMPOS = [0.955, 0.973, 0.991, 1.009, 1.027, 1.045] as const;

/** Mean Kuramoto order parameter R over the final window of 6-reservoir fill traces. */
export function computeKuramotoR(histories: number[][]): number | null {
  const kCount = histories.length;
  if (kCount < 2) return null;
  const len = Math.min(...histories.map(h => h.length));
  if (len < 6) return null;

  const means: number[] = [];
  const sds: number[] = [];
  const velSds: number[] = [];

  for (let k = 0; k < kCount; k++) {
    const h = histories[k];
    let sum = 0;
    for (let t = 0; t < len; t++) sum += h[t];
    const mean = sum / len;
    means.push(mean);
    let sq = 0;
    for (let t = 0; t < len; t++) {
      const d = h[t] - mean;
      sq += d * d;
    }
    sds.push(Math.max(Math.sqrt(sq / len), 1e-6));
    let vsq = 0;
    for (let t = 1; t < len - 1; t++) {
      const dv = 0.5 * (h[t + 1] - h[t - 1]);
      vsq += dv * dv;
    }
    velSds.push(Math.max(Math.sqrt(vsq / Math.max(len - 2, 1)), 1e-6));
  }

  let rSum = 0;
  let count = 0;
  for (let t = 1; t < len - 1; t++) {
    let cosS = 0;
    let sinS = 0;
    for (let k = 0; k < kCount; k++) {
      const x = (histories[k][t] - means[k]) / sds[k];
      const y = (0.5 * (histories[k][t + 1] - histories[k][t - 1])) / velSds[k];
      const phi = Math.atan2(y, x);
      cosS += Math.cos(phi);
      sinS += Math.sin(phi);
    }
    rSum += Math.hypot(cosS, sinS) / kCount;
    count++;
  }
  return count > 0 ? Math.min(Math.max(rSum / count, 0), 1) : null;
}

/** Format top provenance entries (`{ "3": 0.42, "1": 0.28 }`) sorted descending by weight. */
export function topPushSources(sources: Record<string, number> | undefined, limit = 5): { turn: string; sharePct: number }[] {
  if (!sources) return [];
  return Object.entries(sources)
    .filter(([, weight]) => typeof weight === 'number' && Number.isFinite(weight) && weight > 0.005)
    .sort((a, b) => b[1] - a[1])
    .slice(0, limit)
    .map(([turn, weight]) => ({ turn, sharePct: Math.round(weight * 100) }));
}
