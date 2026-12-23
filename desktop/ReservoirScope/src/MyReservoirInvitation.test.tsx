import { Children, isValidElement, type ReactElement, type ReactNode } from 'react';
import { renderToStaticMarkup } from 'react-dom/server';
import { describe, expect, it, vi } from 'vitest';
import MyReservoirConfig, { withInvitation } from './MyReservoirConfig';
import { DEFAULT_SUSTAINED_CONFIG, EMPTY_OPENING, ONE_INVITATION, OPEN_PAGE, LEARNED_MEMORY, RESERVOIR_LED, isContinuousPrompt, validWritingLimits, FRAME_ARM_PROMPT_VERSIONS, OPEN_TIME_PROMPT_VERSIONS, type SustainedConfig } from './myReservoirTypes';

vi.mock('@tauri-apps/api/core', () => ({ invoke: vi.fn(), isTauri: () => true }));

const plainJournal = 'reservoir-journal-inert-plain-contract-no-tag-v1';
const render = (config: SustainedConfig, disabled = false, setConfig = vi.fn()) => renderToStaticMarkup(<MyReservoirConfig config={config} setConfig={setConfig} disabled={disabled}/>);
const invitationOptions = (html: string) => html.match(/Writing invitation<select[^>]*>(.*?)<\/select>/)?.[1] ?? '';

function elements(node: ReactNode): ReactElement<Record<string, unknown>>[] {
  if (!isValidElement<Record<string, unknown>>(node)) return [];
  const result = [node];
  Children.forEach(node.props.children as ReactNode, child => result.push(...elements(child)));
  return result;
}

describe('writing invitation choice', () => {
  it('offers the readout, the plain journal and the open-time invitations in Advanced settings without changing the fresh default', () => {
    const setConfig = vi.fn(), html = render(DEFAULT_SUSTAINED_CONFIG, false, setConfig);
    expect(html.indexOf('Writing invitation')).toBeGreaterThan(html.indexOf('<details class="my-reservoir-advanced">'));
    const options = invitationOptions(html);
    expect(options).toContain('<option value="reservoir-journal-v8" selected="">Current readout (as built)</option>');
    expect(options).toContain(`<option value="${plainJournal}">Plain journal · prior text, no numerical readout</option>`);
    // 0.55.0: the six open-time invitations follow in a group of their own, none selected.
    expect(options).toContain('<optgroup label="Open time · a note and what returns, nothing numeric">');
    const available = OPEN_TIME_PROMPT_VERSIONS.filter(id => !isContinuousPrompt(id));
    expect(options).not.toContain(EMPTY_OPENING);
    expect(options).not.toContain(ONE_INVITATION);
    expect(options).not.toContain(OPEN_PAGE);
    expect(options).not.toContain(LEARNED_MEMORY);
    expect(options).not.toContain(RESERVOIR_LED);
    for (const version of available) expect(options).toMatch(new RegExp(`<option value="${version}">Open time · `));
    expect(options.match(/<option /g)).toHaveLength(2 + available.length);
    expect(options.match(/selected=""/g)).toHaveLength(1);
    expect(DEFAULT_SUSTAINED_CONFIG.promptVersion).toBe('reservoir-journal-v8');
    expect(setConfig).not.toHaveBeenCalled();
  });

  it.each([
    { version: ONE_INVITATION, opening: 'This time is yours.' },
    { version: LEARNED_MEMORY, opening: "This page is yours, Gemma. There's no need to address anyone or offer help." },
    { version: RESERVOIR_LED, opening: "This page is yours, Gemma. There's no need to address anyone or offer help." },
    { version: OPEN_PAGE, opening: "This page is yours, Gemma. There's no need to address anyone or offer help." },
  ] as const)('clears extra messages and caps the advanced form when switching to $version', ({ version, opening }) => {
    const config: SustainedConfig = {
      ...DEFAULT_SUSTAINED_CONFIG, outputTokens: 2048,
      language: { backend: 'ollama', endpoint: 'http://127.0.0.1:11435', model: 'local', contextTokens: 8192, thinking: true },
      openTimeReadings: 'after-note-v1', memoryForm: { kind: 'drop', share: .3 },
      checkInSchedule: { intervalSeconds: 60, endAfterSeconds: 3600, includeTelemetry: true, prompt: 'Hello?' },
    };
    expect(invitationOptions(render(config))).toContain(version);
    const next = { ...config, ...withInvitation(config, version) };
    expect(next).toMatchObject({ memoryForm: { kind: 'none' }, outputTokens: 1024, language: { thinking: false } });
    expect(next.openTimeReadings).toBeUndefined();
    expect(next.checkInSchedule).toBeUndefined();
    expect(validWritingLimits(next)).toBe(true);
    expect(validWritingLimits({ ...next, checkInSchedule: config.checkInSchedule })).toBe(false);
    expect(validWritingLimits({ ...next, language: config.language })).toBe(false);
    const html = render(next);
    expect(html.replaceAll('&#x27;', "'")).toContain(`“${opening}” once`);
    expect(html).toContain('Maximum output tokens per entry<input type="number" min="256" max="1024"');
    expect(validWritingLimits({ ...next, language: { ...next.language, endpoint: 'http://localhost:11434' } })).toBe(false);
    expect(html).not.toContain('Earlier entry returned');
    expect(html).not.toContain('Words left out of what returns');
    expect(html).not.toContain('After the note, send');
  });

  it('selects the plain invitation explicitly without changing model, memory or run settings', () => {
    const config: SustainedConfig = { ...DEFAULT_SUSTAINED_CONFIG, memoryPolicy: 'random-older', memoryRecentExclusion: 3, language: { backend: 'ollama', model: 'chosen:exact', endpoint: 'http://127.0.0.1:11434', contextTokens: 8192, temperature: 0.7, thinking: false } };
    const setConfig = vi.fn(), tree = MyReservoirConfig({ config, setConfig, disabled: false });
    const choice = elements(tree).find(element => element.type === 'select' && element.props.value === 'reservoir-journal-v8')!;
    (choice.props.onChange as (event: { target: { value: string } }) => void)({ target: { value: plainJournal } });
    expect(setConfig).toHaveBeenCalledExactlyOnceWith({ ...config, promptVersion: plainJournal });
    expect(config.promptVersion).toBe('reservoir-journal-v8');
    const html = render(setConfig.mock.calls[0][0]);
    expect(invitationOptions(html)).toContain(`<option value="${plainJournal}" selected="">`);
    expect(html).toContain('a standing plain contract and, when available, one saved entry; no numerical readout or context tag is sent');
    expect(html).toContain('The Earlier entry returned setting chooses the text (latest applied entry by default)');
    expect(html).not.toContain('Each writing opportunity includes all 32 reservoir coordinates');
  });

  it('preserves other research invitations and historical missing versions when displaying settings', () => {
    const setConfig = vi.fn();
    for (const promptVersion of [...FRAME_ARM_PROMPT_VERSIONS.filter(version => version !== plainJournal), 'reservoir-journal-v4'] as const) {
      const html = render({ ...DEFAULT_SUSTAINED_CONFIG, promptVersion }, false, setConfig);
      expect(invitationOptions(html)).toContain(`<option value="${promptVersion}" selected="">Research invitation · ${promptVersion}</option>`);
    }
    const { promptVersion: _version, ...legacy } = DEFAULT_SUSTAINED_CONFIG;
    expect(invitationOptions(render(legacy, false, setConfig))).toContain('<option value="reservoir-journal-v1" selected="">');
    expect(legacy).not.toHaveProperty('promptVersion');
    expect(setConfig).not.toHaveBeenCalled();
  });

  it('keeps the invitation within disabled session controls', () => {
    const html = render({ ...DEFAULT_SUSTAINED_CONFIG, promptVersion: plainJournal }, true);
    expect(html).toMatch(/<fieldset disabled=""><legend>Prepare your reservoir<\/legend>[\s\S]*Writing invitation<select/);
    expect(invitationOptions(html)).toContain(`<option value="${plainJournal}" selected="">`);
    expect(html).toContain('Saved sessions keep the prompt they were created with.');
  });
});
