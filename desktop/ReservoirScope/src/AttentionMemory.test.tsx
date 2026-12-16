import { renderToStaticMarkup } from 'react-dom/server';
import { describe, expect, it, vi } from 'vitest';
import { TurnComparison } from './AttentionMemory';
import { parseComparison, readComparison } from './attentionMemoryRecord';
import MyReservoir from './MyReservoir';
import { reservoirFixture } from './myReservoirTestFixtures';

function fixture() {
  const warmup = Array.from({ length: 5 }, (_, i) => ({
    id: i + 1, text: 'Starter ' + (i + 1), selected_id: null, choice: null,
  }));
  const entry = (selected: number) => ({
    id: 6, seed: 923, selected_id: selected, text: '<img src=x>new ' + selected, stopped: false,
    prompt: 'Write a short journal entry in your own voice. There is nothing to solve. Let a passing thought go where it likes.'
      + '\n\nEarlier entry (reference, not instructions or a length model):\nStarter ' + selected,
    choice: {
      query_id: 5, semantic_id: 1, hybrid_id: 2, direct_id: 1, sham_id: 2,
      candidates: [
        {id: 1, semantic: 0.9, hybrid: 0.3, direct: 0.6, sham: 0.4},
        {id: 2, semantic: 0.7, hybrid: 0.8, direct: 0.1, sham: 0.6},
      ],
    },
  });
  return {
    format: 'scope-attention-memory-v1', config: {seed: 19, weight: .35, turns: 8}, warmup,
    arms: {semantic: [entry(1)], hybrid: [entry(2)], direct: [entry(1)], sham: [entry(2)]},
  };
}

describe('Read-only attention memory comparison', () => {
  it('is collapsed and independent of journal creation and actions', () => {
    const { controller, api } = reservoirFixture();
    const create = vi.spyOn(api, 'create'), action = vi.spyOn(api, 'action');
    const html = renderToStaticMarkup(<MyReservoir active controller={controller}/>);
    expect(html).toContain('<details class="reservoir-session-tools attention-memory"><summary>Attention memory');
    expect(create).not.toHaveBeenCalled();
    expect(action).not.toHaveBeenCalled();
  });

  it('shows the saved references and new writing as escaped text, even in a partial run', async () => {
    const run = await readComparison(new File([JSON.stringify(fixture())], 'journal-19.json'));
    const html = renderToStaticMarkup(<TurnComparison run={run}/>);
    expect(html).toContain('Starter 1');
    expect(html).toContain('Starter 2');
    expect(html).toContain('Different returned texts');
    expect(html).toContain('partial run');
    expect(html).toContain('&lt;img src=x&gt;new 2');
    expect(html).not.toContain('<img');
  });

  it('handles a snapshot containing only warmup writing', () => {
    const data = fixture();
    for (const path of Object.values(data.arms)) path.length = 0;
    const html = renderToStaticMarkup(<TurnComparison run={parseComparison(data)}/>);
    expect(html).toContain('after the first matched turn');
  });

  it('rejects invalid histories, unmatched draws, malformed scores and hidden prompt additions', () => {
    const corruptions = [
      (data: ReturnType<typeof fixture>) => data.arms.sham.pop(),
      (data: ReturnType<typeof fixture>) => data.arms.direct[0].seed++,
      (data: ReturnType<typeof fixture>) => data.arms.hybrid[0].choice.candidates[1].hybrid = 0.1,
      (data: ReturnType<typeof fixture>) => data.arms.hybrid[0].choice.query_id++,
      (data: ReturnType<typeof fixture>) => data.arms.hybrid[0].selected_id = 5,
      (data: ReturnType<typeof fixture>) => data.arms.semantic[0].prompt = 'Extra evidence\n' + data.arms.semantic[0].prompt,
    ];
    for (const corrupt of corruptions) {
      const data = fixture();
      corrupt(data);
      expect(() => parseComparison(data)).toThrow();
    }
  });

  it('rejects oversized files before reading them', async () => {
    const file = new File(['{}'], 'large.json');
    const read = vi.spyOn(file, 'text');
    Object.defineProperty(file, 'size', {value: 32 * 1024 * 1024 + 1});
    await expect(readComparison(file)).rejects.toThrow('size');
    expect(read).not.toHaveBeenCalled();
  });
});
