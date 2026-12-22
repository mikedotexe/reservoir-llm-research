import { renderToStaticMarkup } from 'react-dom/server';
import { describe, expect, it, vi } from 'vitest';
import OpenTimeSetup from './OpenTimeSetup';
import { DEFAULT_OPEN_TIME, openTimeChoicesOf, openTimeConfig } from './openTime';
import { checkMetalAtStart, METAL_ENDPOINT, metalWriterBlock, forServer, startingPoint, writerResetWarning } from './studioSetup';

vi.mock('@tauri-apps/api/core', () => ({ invoke: vi.fn(), isTauri: () => true }));

const choices = { ...DEFAULT_OPEN_TIME, endpoint: METAL_ENDPOINT, model: 'local:31b' };
const idle = { session: null, turns: 0, served_name: choices.model, writing_turn: null };

describe('Metal setup in the desktop app', () => {
  it('defaults to a model-only start on Metal and refuses a legacy writer for that condition', async () => {
    const fresh = { ...forServer(DEFAULT_OPEN_TIME, METAL_ENDPOINT), model: choices.model };
    const html = renderToStaticMarkup(<OpenTimeSetup disabled={false} initial={fresh} onStart={vi.fn()}/>);
    expect(html).toContain('No opening note');
    expect(html).toContain('Only the model’s turn header.');
    expect(html).not.toContain('There is plenty of open time ahead');
    expect(html).not.toContain('What survives rounding?');
    expect((await checkMetalAtStart(fresh, async () => idle)).ready).toBe(false);
    const previous = { ...idle, engine: 'chronotope3d' as const, model_only_start: true };
    expect((await checkMetalAtStart(fresh, async () => previous)).ready).toBe(false);
    expect((await checkMetalAtStart(choices, async () => previous)).ready).toBe(true);
    const compatible = { ...previous, model_only_flow: 1 };
    expect((await checkMetalAtStart(fresh, async () => compatible)).ready).toBe(true);
    expect((await checkMetalAtStart(fresh, async () => ({ ...compatible, model_only_flow: 0 }))).ready).toBe(false);
    expect((await checkMetalAtStart(fresh, async () => ({ ...compatible, model_only_start: false }))).ready).toBe(false);
    expect((await checkMetalAtStart(fresh, async () => ({ ...compatible, writing_turn: 2 }))).ready).toBe(false);
    expect((await checkMetalAtStart(fresh, async () => ({ ...compatible, engine: 'six' }))).ready).toBe(false);
  });

  it('starts One invitation only with a compatible idle Metal writer', async () => {
    const next = forServer(choices, METAL_ENDPOINT, 'one-invitation');
    expect(next).toMatchObject({ invitation: 'yours', entries: 8, readings: false, returns: 'none', loss: 'whole' });
    expect(startingPoint({ ...next, entries: 17 })).toBe('one-invitation');
    const html = renderToStaticMarkup(<OpenTimeSetup disabled={false} initial={next} onStart={vi.fn()}/>);
    expect(html).toContain('This time is yours.</pre>');
    expect(html).toContain('1,024 tokens');
    expect(html).toContain('Scheduled turns');
    expect(html).toContain('Reservoir steps per turn');
    expect(html).toContain('Temperature');
    expect(html).toContain('System message<select disabled');
    expect(html).not.toContain('What survives rounding?');
    const writer = { ...idle, engine: 'chronotope3d' as const, model_only_start: true, model_only_flow: 1 };
    expect((await checkMetalAtStart(next, async () => writer)).ready).toBe(false);
    const compatible = { ...writer, one_invitation: 1 };
    expect((await checkMetalAtStart(next, async () => compatible)).ready).toBe(true);
    for (const changed of [{ one_invitation: 2 }, { model_only_flow: 0 }, { model_only_start: false }, { writing_turn: 2 }]) {
      expect((await checkMetalAtStart(next, async () => ({ ...compatible, ...changed }))).ready).toBe(false);
    }
  });

  it('waits for a writer report even when a copied model name is available', () => {
    const html = renderToStaticMarkup(<OpenTimeSetup disabled={false} initial={choices} onStart={vi.fn()}/>);
    expect(html).toContain('Metal writer status is unavailable');
    expect(html).toContain('data-ready="false"');
    expect(html).toContain('class="primary-button" disabled="">Start');
  });

  it('offers Open page with the exact opening and requires both Metal capabilities at Start', async () => {
    const next = forServer(choices, METAL_ENDPOINT, 'open-page');
    expect(next).toMatchObject({ invitation: 'page', entries: 8, readings: false, returns: 'none', loss: 'whole' });
    expect(startingPoint({ ...next, entries: 17 })).toBe('open-page');
    const html = renderToStaticMarkup(<OpenTimeSetup disabled={false} initial={next} onStart={vi.fn()}/>).replaceAll('&#x27;', "'");
    expect(html).toContain("This page is yours, Gemma. There's no need to address anyone or offer help.</pre>");
    expect(html).toContain('Open page · Experimental');
    expect(html).toContain('A single token counts as a turn. Silence counts too');
    expect(html).toContain('Later turns add no user message unless you send a note.');
    expect(html).toContain('Scope sends no automatic excerpts.');
    expect(html).toContain('older turns or part of a long reply');
    expect(html).toContain('1,024 tokens');
    expect(html).toContain('aria-pressed="true">8</button>');
    expect(html).toContain('System message<select disabled');
    const legacy = { ...idle, engine: 'chronotope3d' as const, model_only_start: true, model_only_flow: 1, one_invitation: 1 };
    expect(metalWriterBlock(legacy, choices.model, 'page')?.message).toContain('Open page');
    expect(metalWriterBlock(legacy, choices.model, 'yours')).toBeNull();
    const compatible = { ...legacy, open_page: 1 };
    expect((await checkMetalAtStart(next, async () => compatible)).ready).toBe(true);
    for (const changed of [{ open_page: undefined }, { open_page: 2 }, { one_invitation: 0 }, { model_only_flow: 0 }, { writing_turn: 1 }]) {
      expect((await checkMetalAtStart(next, async () => ({ ...compatible, ...changed }))).ready).toBe(false);
    }
  });

  it('keeps the Learned memory preset separate on repeat and checks the complete writer capability', async () => {
    const next = forServer(choices, METAL_ENDPOINT, 'learned-memory');
    expect(next).toMatchObject({ invitation: 'learned', entries: 12, model: choices.model, readings: false, returns: 'none', loss: 'whole' });
    const config = openTimeConfig(next);
    expect(config).toMatchObject({ promptVersion: 'reservoir-journal-open-time-learned-v1', maximumSteps: 361 });
    expect(openTimeChoicesOf(config)).toEqual(next);
    expect(startingPoint({ ...next, entries: 17 })).toBe('learned-memory');
    expect(forServer(next, DEFAULT_OPEN_TIME.endpoint).invitation).not.toBe('learned');
    const render = (entries: number) =>
      renderToStaticMarkup(<OpenTimeSetup disabled={false} initial={{ ...next, entries }} onStart={vi.fn()}/>).replaceAll('&#x27;', "'");
    const html = render(next.entries);
    expect(html).toContain("This page is yours, Gemma. There's no need to address anyone or offer help.</pre>");
    expect(html).toContain('Learned memory · Experimental');
    expect(html).toContain('aria-pressed="true">12</button>');
    expect(html).toContain('Silence counts too');
    expect(html).toContain('last complete reply with any attached note');
    expect(html).toContain('After two complete replies');
    expect(html).toContain('Scope sends no automatic excerpts.');
    expect(html).not.toContain('Two turns can only warm up');
    expect(render(2)).toContain('Two turns can only warm up');
    const page = { ...idle, engine: 'chronotope3d' as const, model_only_start: true, model_only_flow: 1, one_invitation: 1, open_page: 1 };
    expect(metalWriterBlock(page, choices.model, 'learned')?.message).toContain('Learned memory');
    expect(metalWriterBlock(page, choices.model, 'page')).toBeNull();
    const compatible = { ...page, learned_memory: 1 };
    const torus = { ...compatible, engine: 'torus3d' as const };
    expect(metalWriterBlock(torus, choices.model, 'learned')?.message).toContain('chronotope3d');
    expect(metalWriterBlock(torus, choices.model, 'page')).toBeNull();
    expect((await checkMetalAtStart(next, async () => ({ ...compatible, engine: undefined }))).ready).toBe(false);
    expect((await checkMetalAtStart(next, async () => compatible)).ready).toBe(true);
    for (const changed of [{ learned_memory: 0 }, { learned_memory: 2 }, { open_page: undefined }, { one_invitation: 0 },
      { model_only_flow: 0 }, { model_only_start: false }, { writing_turn: 3 }, { engine: 'six' as const }]) {
      expect((await checkMetalAtStart(next, async () => ({ ...compatible, ...changed }))).ready).toBe(false);
    }
  });

  it('offers Reservoir-led explicitly and verifies its capability in addition to Learned memory', async () => {
    const next = forServer(choices, METAL_ENDPOINT, 'prime');
    const config = openTimeConfig(next);
    expect(config).toMatchObject({ promptVersion: 'reservoir-journal-open-time-prime-v1', maximumSteps: 361 });
    expect(openTimeChoicesOf(config)).toEqual(next);
    expect(startingPoint({ ...next, entries: 17 })).toBe('prime');
    expect(forServer(next, DEFAULT_OPEN_TIME.endpoint).invitation).not.toBe('prime');
    const html = renderToStaticMarkup(<OpenTimeSetup disabled={false} initial={next} onStart={vi.fn()}/>);
    expect(html).toContain('Reservoir-led · Experimental');
    expect(html).toContain('This page is yours, Gemma.');
    expect(html).toContain('Metal · 12 opportunities');
    expect(html).toContain('A quiet window passes without a model call.');
    expect(html).toContain('Your notes and unfinished replies go straight to the writer.');
    expect(html).toContain('Scope sends no automatic excerpts.');
    expect(html).toContain('aria-pressed="true">12</button>');
    const learned = { ...idle, engine: 'chronotope3d' as const, model_only_start: true, model_only_flow: 1,
      one_invitation: 1, open_page: 1, learned_memory: 1 };
    expect(metalWriterBlock(learned, choices.model, 'learned')).toBeNull();
    expect(metalWriterBlock(learned, choices.model, 'prime')?.message).toContain('Reservoir-led');
    const capable = { ...learned, prime_mover: 1 };
    expect((await checkMetalAtStart(next, async () => capable)).ready).toBe(true);
    for (const changed of [{ prime_mover: 2 }, { prime_mover: 0 }, { learned_memory: undefined },
      { open_page: undefined }, { one_invitation: 0 }, { model_only_flow: 0 }, { model_only_start: false },
      { writing_turn: 2 }, { engine: 'torus3d' as const }]) {
      expect((await checkMetalAtStart(next, async () => ({ ...capable, ...changed }))).ready).toBe(false);
    }
  });

  it('leaves manual Ollama and injected inventories independent of Metal status', () => {
    const local = { ...choices, endpoint: 'http://localhost:11500' };
    for (const setup of [
      <OpenTimeSetup disabled={false} initial={local} onStart={vi.fn()}/>,
      <OpenTimeSetup disabled={false} initial={choices} modelsApi={{ list: vi.fn() }} onStart={vi.fn()}/>,
    ]) {
      const html = renderToStaticMarkup(setup);
      expect(html).toContain('class="primary-button">Start');
      expect(html).not.toContain('Metal writer status is unavailable');
    }
  });

  it('checks again at Start and reports a writer that got busy, changed model or disappeared', async () => {
    expect(metalWriterBlock(idle, choices.model)).toBeNull();
    const read = vi.fn()
      .mockResolvedValueOnce({ ...idle, writing_turn: 1 })
      .mockResolvedValueOnce({ ...idle, served_name: 'other:12b' })
      .mockResolvedValueOnce(null)
      .mockRejectedValueOnce(new Error('offline'));
    for (const expected of ['busy', 'other:12b', 'unavailable', 'unavailable']) {
      const fresh = await checkMetalAtStart(choices, read);
      expect(fresh.ready).toBe(false);
      expect(metalWriterBlock(fresh.writer, choices.model)?.message).toContain(expected);
    }
    expect(read.mock.calls).toEqual(Array(4).fill([METAL_ENDPOINT]));
  });

  it('requires an explicit model and idle signal, without excluding a prior idle session', async () => {
    for (const status of [{ ...idle, served_name: undefined }, { ...idle, writing_turn: undefined }]) {
      expect((await checkMetalAtStart(choices, async () => status)).ready).toBe(false);
    }
    for (const writer of [idle, { ...idle, session: 'saved-run', turns: 24 }]) {
      expect(await checkMetalAtStart(choices, async () => writer)).toEqual({ writer, ready: true });
    }
  });

  it('warns about resetting an existing session even after a silent opening', () => {
    expect(writerResetWarning(null)).toBeNull();
    expect(writerResetWarning(idle)).toBeNull();
    expect(writerResetWarning({ ...idle, session: 'silent', turns: 0 })).toContain('requests a reset');
    expect(writerResetWarning({ ...idle, turns: 3 })).toContain('3 turns');
  });
});
