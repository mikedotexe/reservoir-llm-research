import { useEffect, useId, useMemo, useRef, useState } from 'react';
import { computeKuramotoR, SIX_RESERVOIR_COLORS, SIX_RESERVOIR_TEMPOS, topPushSources } from './sixReservoirsMath';

export interface SixReservoirsData {
  histories: number[][];
  coupling: 'coupled' | 'isolated';
  source: 'own' | 'other' | 'none';
  strength: number;
  maxStrength?: number;
  sources?: Record<string, number>;
  coherence?: number | null;
  turn?: number | null;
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
  const cap = data.maxStrength ?? 0.145;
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
  const strengthShare = cap > 0 ? Math.min(Math.max(data.strength / cap, 0), 1) : 0;

  return (
    <section className="six-reservoirs-panel" aria-labelledby={labelId}>
      <header className="six-reservoirs-header">
        <div>
          <span className="eyebrow">BENEATH THE WORDS · SIX RESERVOIRS</span>
          <h2 id={labelId}>
            Six reservoirs{' '}
            <small>
              {data.coupling === 'coupled' ? 'in step (coupled)' : 'each on its own'}
              {data.source === 'none' ? ' · recorded only (unapplied)' : data.source === 'other' ? ' · another session’s past' : ''}
              {typeof data.turn === 'number' ? ` · turn ${data.turn}` : ''}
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
        Six reservoirs blend this writer’s own entries from two or more turns back and add that blend inside the model while it writes. The page it is shown stays whole.
      </p>

      <div className="six-reservoirs-chart">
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
      </div>

      <dl className="six-reservoirs-metrics">
        <div>
          <dt>In step (R)</dt>
          <dd>{coherence === null ? '—' : coherence.toFixed(2)}</dd>
        </div>
        <div>
          <dt>Current push</dt>
          <dd>
            {(data.strength * 100).toFixed(1)}% <small>/ {(cap * 100).toFixed(1)}% cap</small>
            <span className="six-reservoirs-push-bar" aria-hidden="true">
              <span style={{ width: `${(strengthShare * 100).toFixed(1)}%` }} />
            </span>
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
      </dl>

      {provenance.length > 0 && (
        <p className="six-reservoirs-sources my-reservoir-small">
          <strong>Made of:</strong>{' '}
          {provenance.map(item => `turn ${item.turn} (${item.sharePct}%)`).join(' · ')}
        </p>
      )}
    </section>
  );
}
