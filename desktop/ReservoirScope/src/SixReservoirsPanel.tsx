import { useEffect, useId, useMemo, useRef, useState } from 'react';
import type { BeneathBraggSummary, BeneathGeometrySummary, BeneathIntervention } from './myReservoirTypes';
import { computeKuramotoR, SIX_RESERVOIR_COLORS, SIX_RESERVOIR_TEMPOS, topPushSources } from './sixReservoirsMath';

export interface SixReservoirsData {
  histories: number[][];
  coupling: 'coupled' | 'isolated';
  source: 'own' | 'other' | 'none';
  strength?: number;
  intervention?: BeneathIntervention;
  maxStrength?: number;
  sources?: Record<string, number>;
  coherence?: number | null;
  turn?: number | null;
  engine?: 'six' | 'cube3d' | 'torus3d' | 'chronotope3d';
  pushLayer?: number;
  writingTurn?: number | null;
  bragg?: BeneathBraggSummary | null;
  geometry?: BeneathGeometrySummary | null;
}

/**
 * Six reservoirs panel (0.58.0, PLAN-0.58.0.md B5):
 * Draws the six fills over the step window between entries against the 55–78% natural band,
 * reports how in step they are (Kuramoto R), the push strength and provenance, and an
 * optional muted-by-default Web Audio detuned beat synth so you can hear them fall into step.
 */
export default function SixReservoirsPanel({ data }: { data: SixReservoirsData }) {
  const labelId = useId();
  const [soundOn, setSoundOn] = useState(false);
  const audioRef = useRef<{ ctx: AudioContext; gains: GainNode[]; oscs: OscillatorNode[] } | null>(null);

  const histories = data.histories ?? [];
  const maxLen = Math.max(0, ...histories.map(h => h.length));
  const cap = data.maxStrength;
  const coherence = useMemo(
    () => (typeof data.coherence === 'number' ? data.coherence : computeKuramotoR(histories)),
    [data.coherence, histories],
  );
  const provenance = useMemo(() => topPushSources(data.sources, 6), [data.sources]);
  const latestFills = useMemo(() => histories.map(h => (h.length ? h[h.length - 1] : null)), [histories]);

  // Optional gentle Web Audio beat synth (muted by default; zero sound unless user toggles on).
  useEffect(() => {
    if (!soundOn) {
      if (audioRef.current) {
        audioRef.current.oscs.forEach(o => { try { o.stop(); } catch { /* already stopped */ } });
        void audioRef.current.ctx.close().catch(() => {});
        audioRef.current = null;
      }
      return;
    }
    const Ctor = typeof window !== 'undefined' ? (window.AudioContext || (window as unknown as { webkitAudioContext?: typeof AudioContext }).webkitAudioContext) : undefined;
    if (!Ctor) return;
    const ctx = new Ctor();
    const master = ctx.createGain();
    master.gain.value = 0.045;
    master.connect(ctx.destination);
    const oscs: OscillatorNode[] = [];
    const gains: GainNode[] = [];
    for (let k = 0; k < 6; k++) {
      const osc = ctx.createOscillator();
      const gain = ctx.createGain();
      osc.type = 'sine';
      osc.frequency.value = 146.83 * SIX_RESERVOIR_TEMPOS[k];
      gain.gain.value = 0.14;
      osc.connect(gain);
      gain.connect(master);
      osc.start();
      oscs.push(osc);
      gains.push(gain);
    }
    audioRef.current = { ctx, gains, oscs };
    return () => {
      oscs.forEach(o => { try { o.stop(); } catch { /* ignore */ } });
      void ctx.close().catch(() => {});
      audioRef.current = null;
    };
  }, [soundOn]);

  useEffect(() => {
    const audio = audioRef.current;
    if (!audio) return;
    const now = audio.ctx.currentTime;
    latestFills.forEach((fill, k) => {
      if (fill === null || !audio.gains[k] || !audio.oscs[k]) return;
      const open = Math.min(Math.max((fill - 54.0) / 24.0, 0), 1);
      audio.gains[k].gain.setTargetAtTime(0.05 + 0.18 * open, now, 0.15);
      audio.oscs[k].frequency.setTargetAtTime(146.83 * SIX_RESERVOIR_TEMPOS[k] * (0.98 + 0.04 * open), now, 0.15);
    });
  }, [latestFills]);

  const width = 420;
  const height = 140;
  const padX = 28;
  const padY = 12;
  const minPct = 45;
  const maxPct = 88;
  const xFor = (i: number) => (maxLen <= 1 ? padX : padX + (i / (maxLen - 1)) * (width - padX - 10));
  const yFor = (pct: number) => padY + ((maxPct - Math.min(Math.max(pct, minPct), maxPct)) / (maxPct - minPct)) * (height - 2 * padY);

  const bandTop = yFor(78);
  const bandBottom = yFor(55);
  const measured = data.intervention === 'layers' ? data.strength : undefined;
  const strengthShare = measured != null && cap != null && cap > 0 ? Math.min(Math.max(measured / cap, 0), 1) : null;
  const isChrono3d = data.engine === 'chronotope3d';
  const isTorus3d = data.engine === 'torus3d' || isChrono3d;
  const is3d = data.engine === 'cube3d' || isTorus3d;
  const boost = data.geometry?.last_reconsolidation;
  const before = boost?.weight_before, after = boost?.weight_after;

  return (
    <section className="six-reservoirs-panel" aria-labelledby={labelId}>
      <header className="six-reservoirs-header">
        <div>
          <h2 id={labelId}>
            {isChrono3d ? '3-D Wave Chronotope' : isTorus3d ? '3-D Toroidal Hippocampus' : is3d ? '3-D Spatial Hippocampus' : 'Six reservoirs'}{' '}
            <small>
              {data.coupling === 'coupled'
                ? (isChrono3d ? '50 Hz real-time · Keplerian parallax' : isTorus3d ? 'W = ±1 pillar ring · zero user turns' : is3d ? '3-D 1/r² wave-coupled' : 'in step (coupled)')
                : 'each on its own'}
              {typeof data.pushLayer === 'number' ? ` · L${data.pushLayer}` : ''}
              {data.source === 'none' ? ' · recorded only (unapplied)' : data.source === 'other' ? ' · another session’s past' : ''}
              {typeof data.turn === 'number' ? ` · turn ${data.turn}` : ''}
              {typeof data.writingTurn === 'number' ? ` · writing #${data.writingTurn}…` : ''}
            </small>
          </h2>
        </div>
        <button
          type="button"
          className="six-reservoirs-sound"
          aria-pressed={soundOn}
          onClick={() => setSoundOn(on => !on)}
        >
          {soundOn ? 'Mute beat' : 'Listen to the beat'}
        </button>
      </header>

      <p className="my-reservoir-small">
        {data.intervention === 'output' ? 'The writer adjusted token scores. This record cannot establish whether the sampled words changed.'
          : data.intervention === 'layers' ? 'The writer recorded a direct adjustment to hidden layers during generation.'
          : data.intervention === 'none' ? 'No crystal or layer adjustment recorded.'
          : 'The writer did not report which intervention ran.'}
      </p>

      <div className="six-reservoirs-chart" style={is3d && data.geometry?.planet_positions?.length ? { display: 'grid', gridTemplateColumns: '1.45fr 1fr', gap: '0.65rem', alignItems: 'center' } : undefined}>
        <svg viewBox={`0 0 ${width} ${height}`} role="img" aria-label="Six reservoir fills over the step window against the 55 to 78 percent band">
          <rect x={padX} y={bandTop} width={width - padX - 10} height={bandBottom - bandTop} fill="rgba(145, 186, 255, 0.08)" />
          <line x1={padX} y1={bandTop} x2={width - 10} y2={bandTop} stroke="#2b3a52" strokeDasharray="3 3" />
          <line x1={padX} y1={bandBottom} x2={width - 10} y2={bandBottom} stroke="#2b3a52" strokeDasharray="3 3" />
          <text x={4} y={bandTop + 3} fontSize="9" fill="#8ea4c2">78%</text>
          <text x={4} y={bandBottom + 3} fontSize="9" fill="#8ea4c2">55%</text>
          {histories.slice(0, 6).map((trace, k) => {
            if (!trace.length) return null;
            const d = trace.map((pct, i) => `${i === 0 ? 'M' : 'L'}${xFor(i).toFixed(1)},${yFor(pct).toFixed(1)}`).join(' ');
            return (
              <path
                key={k}
                d={d}
                fill="none"
                stroke={SIX_RESERVOIR_COLORS[k % SIX_RESERVOIR_COLORS.length]}
                strokeWidth="1.6"
                strokeOpacity="0.9"
              />
            );
          })}
        </svg>
        {is3d && data.geometry?.planet_positions?.length ? (() => {
          const pts = data.geometry.planet_positions;
          const cells = data.geometry.placed_cells ?? [];
          const bonds = data.geometry.bonds ?? [];
          const iso = (z: number, y: number, x: number) => {
            const cz = z - 9, cy = y - 9, cx = x - 9;
            return {
              sx: 95 + (cx - cz * 0.58) * 6.2,
              sy: 72 + (cy * 0.82 + (cx + cz) * 0.28) * 5.6,
              depth: cz,
            };
          };
          const corners = [
            iso(2, 2, 2), iso(2, 2, 16), iso(2, 16, 16), iso(2, 16, 2),
            iso(16, 2, 2), iso(16, 2, 16), iso(16, 16, 16), iso(16, 16, 2),
          ];
          const edges: [number, number][] = [
            [0, 1], [1, 2], [2, 3], [3, 0],
            [4, 5], [5, 6], [6, 7], [7, 4],
            [0, 4], [1, 5], [2, 6], [3, 7],
          ];
          return (
            <svg viewBox="0 0 190 144" role="img" aria-label="19 by 19 by 19 3-D wave room with 6 orbiting bodies and placed structures">
              {edges.map(([a, b], idx) => (
                <line
                  key={`e-${idx}`}
                  x1={corners[a].sx.toFixed(1)}
                  y1={corners[a].sy.toFixed(1)}
                  x2={corners[b].sx.toFixed(1)}
                  y2={corners[b].sy.toFixed(1)}
                  stroke="#243349"
                  strokeWidth="0.9"
                />
              ))}
              {bonds.map((bd, idx) => {
                const pa = pts[bd.a], pb = pts[bd.b];
                if (!pa || !pb) return null;
                const ia = iso(pa[0], pa[1], pa[2]), ib = iso(pb[0], pb[1], pb[2]);
                return (
                  <line
                    key={`b-${idx}`}
                    x1={ia.sx.toFixed(1)}
                    y1={ia.sy.toFixed(1)}
                    x2={ib.sx.toFixed(1)}
                    y2={ib.sy.toFixed(1)}
                    stroke="#6ba4ff"
                    strokeOpacity={(0.18 + 0.55 * bd.strength).toFixed(2)}
                    strokeWidth={(0.7 + 1.4 * bd.strength).toFixed(2)}
                  />
                );
              })}
              {cells.map((c, idx) => {
                const [cz, cy, cx] = c.coords;
                const ic = iso(cz, cy, cx);
                const isGlass = c.material === 'glass';
                return (
                  <rect
                    key={`c-${idx}`}
                    x={(ic.sx - 3.5).toFixed(1)}
                    y={(ic.sy - 3.5).toFixed(1)}
                    width="7"
                    height="7"
                    rx={isGlass ? '1.5' : '0'}
                    fill={isGlass ? 'rgba(94, 234, 212, 0.35)' : 'rgba(251, 191, 36, 0.35)'}
                    stroke={isGlass ? '#5eead4' : '#fbbf24'}
                    strokeWidth="1.1"
                  />
                );
              })}
              {pts.slice(0, 6).map((p, k) => {
                const ip = iso(p[0], p[1], p[2]);
                const r = Math.max(2.8, 4.3 + ip.depth * 0.16);
                const col = SIX_RESERVOIR_COLORS[k % SIX_RESERVOIR_COLORS.length];
                return (
                  <g key={`p-${k}`}>
                    <circle cx={ip.sx.toFixed(1)} cy={ip.sy.toFixed(1)} r={(r + 2.2).toFixed(1)} fill={col} fillOpacity="0.18" />
                    <circle cx={ip.sx.toFixed(1)} cy={ip.sy.toFixed(1)} r={r.toFixed(1)} fill={col} stroke="#0b111b" strokeWidth="0.8" />
                    <text x={(ip.sx + 5).toFixed(1)} y={(ip.sy + 3).toFixed(1)} fontSize="8" fill="#cbd5e1">{k}</text>
                  </g>
                );
              })}
              {(data.geometry?.beacon_positions ?? []).slice(0, 6).map((bp, bIdx) => {
                const ib = iso(bp[0], bp[1], bp[2]);
                return (
                  <circle
                    key={`star-${bIdx}`}
                    cx={ib.sx.toFixed(1)}
                    cy={ib.sy.toFixed(1)}
                    r="2.1"
                    fill="#fef08a"
                    stroke="#f59e0b"
                    strokeWidth="0.7"
                  />
                );
              })}
              <text x="6" y="138" fontSize="8" fill="#8ea4c2">
                {isChrono3d ? '19³ chronotope · 6 Kepler stars' : isTorus3d ? '19³ torus · 5×5×19 pillar' : `19³ room${cells.length ? ` · ${cells.length} placed` : ''}`}
              </text>
            </svg>
          );
        })() : null}
      </div>

      <dl className="six-reservoirs-metrics">
        <div>
          <dt>In step (R)</dt>
          <dd>{coherence === null ? '—' : coherence.toFixed(2)}</dd>
        </div>
        <div>
          <dt>{data.intervention === 'layers' ? 'Peak layer push' : 'Crystal or layer adjustment'}</dt>
          <dd>
            {measured != null ? <>{(measured * 100).toFixed(1)}%
              {strengthShare !== null && cap != null && <>
                <small> / {(cap * 100).toFixed(1)}% cap</small>
                <span className="six-reservoirs-push-bar" aria-hidden="true">
                  <span style={{ width: `${(strengthShare * 100).toFixed(1)}%` }} />
                </span>
              </>}</> : data.intervention === 'output' ? 'Token scores' : data.intervention === 'none' ? 'None' : 'Unknown'}
          </dd>
        </div>
        <div>
          <dt>Latest fills</dt>
          <dd className="six-reservoirs-fills">
            {latestFills.map((pct, k) => (
              <span key={k} style={{ color: SIX_RESERVOIR_COLORS[k % SIX_RESERVOIR_COLORS.length] }}>
                R{k} {pct === null ? '—' : `${pct.toFixed(1)}%`}
              </span>
            ))}
          </dd>
        </div>
        {is3d && (
          <div>
            <dt>19³ Spin-+6 Bragg</dt>
            <dd>
              {data.bragg?.active && data.bragg.top_turn !== null
                ? <>Turn #{data.bragg.top_turn} <small>· res {data.bragg.resonance.toFixed(2)}{typeof data.bragg.gap_turns === 'number' ? ` (gap ${data.bragg.gap_turns})` : ''}</small></>
                : <small>{(data.geometry?.crystal_episodes ?? 0) > 0 ? `${data.geometry?.crystal_episodes} gratings` : 'warming up (turns 1–2)'}</small>}
            </dd>
          </div>
        )}
        {isChrono3d && data.geometry && (
          <div>
            <dt>Proper / metabolic τ</dt>
            <dd>
              {(data.geometry.proper_time_sec ?? 0).toFixed(0)}s{' '}
              <small>
                · τ<sub>m</sub> {(data.geometry.metabolic_tau_sec ?? 0).toFixed(0)}s ({(data.geometry.tempo_multiplier ?? 1).toFixed(2)}×)
                {data.geometry.daemon_50hz ? ' · 50 Hz live' : ''}
              </small>
            </dd>
          </div>
        )}
        {isChrono3d && data.geometry && (
          <div>
            <dt>Novelty &amp; landmarks</dt>
            <dd>
              flash {(data.geometry.last_novelty_flash ?? 0).toFixed(2)}{' '}
              <small>
                · Kerr {(data.geometry.last_kerr_gate ?? 0).toFixed(2)} · {data.geometry.kerr_landmarks_count ?? 0} landmarks
              </small>
            </dd>
          </div>
        )}
        {isChrono3d && data.geometry && (
          <div>
            <dt>Sleep avalanches &amp; parallax</dt>
            <dd>
              {data.geometry.sleep_consolidations ?? 0} H<sub>6</sub>→H<sub>1</sub>{' '}
              <small>
                · {data.geometry.avalanche_count ?? 0} avalanches · ΔΦ {(data.geometry.last_parallax_rad ?? 0).toFixed(2)} rad
              </small>
            </dd>
          </div>
        )}
        {isTorus3d && data.geometry && (
          <div>
            <dt>Toroidal supercurrent</dt>
            <dd>
              W = {(data.geometry.winding_w ?? 0) > 0 ? `+${data.geometry.winding_w}` : `${data.geometry.winding_w ?? 0}`}{' '}
              <small>
                · J<sub>θ</sub> {(data.geometry.j_theta ?? 0) >= 0 ? `+${(data.geometry.j_theta ?? 0).toFixed(4)}` : (data.geometry.j_theta ?? 0).toFixed(4)}
                {typeof data.geometry.vessel_diversity === 'number' ? ` · div ${data.geometry.vessel_diversity.toFixed(2)}` : ''}
                {typeof data.geometry.continuous_kv_tokens === 'number' ? ` · KV ${data.geometry.continuous_kv_tokens}` : ''}
              </small>
            </dd>
          </div>
        )}
        {isTorus3d && data.geometry && (
          <div>
            <dt>Bragg → KV reconsolidation</dt>
            <dd>
              {boost?.reconsolidated === true
                ? (
                  <>
                    Re-brightened #{boost.breath}{' '}
                    <small>
                      {before != null && after != null && Number.isFinite(before) && Number.isFinite(after)
                        ? `(${before.toFixed(2)} → ${after.toFixed(2)})` : 'weights unavailable'}
                    </small>
                  </>
                )
                : <small>No cache boost recorded</small>}
            </dd>
          </div>
        )}
        {isTorus3d && data.geometry && (
          <div>
            <dt>Sovereign silence</dt>
            <dd>
              {data.geometry.last_rest?.rested
                ? (
                  <>
                    {data.geometry.last_rest.rest_ticks} ticks{' '}
                    <small>
                      · {data.geometry.last_rest.wake_reason === 'archive_crest_emergence'
                        ? `woke on archive #${data.geometry.last_rest.woke_memory_turn ?? '?'}`
                        : (data.geometry.last_rest.wake_reason === 'bragg_crest_resonance' || data.geometry.last_rest.wake_reason === 'bragg_avalanche_resonance')
                          ? `woke on Bragg #${data.geometry.last_rest.woke_memory_turn ?? '?'}`
                          : 'quiet crest'}
                    </small>
                  </>
                )
                : <small>continuous flow</small>}
            </dd>
          </div>
        )}
        {data.engine === 'cube3d' && data.geometry && (
          <div>
            <dt>3-D planet drift</dt>
            <dd>
              {(data.geometry.planet_drift_step ?? 0).toFixed(2)} vx{' '}
              <small>
                · min {(data.geometry.planet_min_dist ?? 0).toFixed(2)} vx{data.geometry.planet_closest_pair ? ` (${data.geometry.planet_closest_pair})` : ''}
                {typeof data.geometry.planet_weight_shift_total === 'number' ? ` · ΔW ${data.geometry.planet_weight_shift_total.toFixed(2)}` : ''}
              </small>
            </dd>
          </div>
        )}
        {is3d && data.geometry && (
          <div>
            <dt>Ambient reception</dt>
            <dd>
              {(() => {
                const lvl = data.geometry.ambient_gain_level ?? 0;
                const mult = data.geometry.ambient_gain ?? 1.0;
                return (
                  <>
                    {lvl > 0 ? `+${lvl}` : `${lvl}`} <small>· {mult.toFixed(2)}× of 1.0× shared bath (range −3..+3)</small>
                  </>
                );
              })()}
            </dd>
          </div>
        )}
      </dl>

      {provenance.length > 0 && (
        <p className="six-reservoirs-sources my-reservoir-small">
          <strong>Writer sources</strong>{' '}
          {provenance.map(item => `turn ${item.turn} (${item.sharePct}%)`).join(' · ')}
        </p>
      )}
      {data.engine === 'cube3d' && data.geometry?.last_action?.summary && (
        <p className="six-reservoirs-sources my-reservoir-small">
          <strong>Room action:</strong> {data.geometry.last_action.summary}
        </p>
      )}
    </section>
  );
}
