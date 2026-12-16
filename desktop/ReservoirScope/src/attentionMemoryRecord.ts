export const conditions = {
  semantic: 'Meaning alone',
  hybrid: 'Meaning + reservoir',
  direct: 'Meaning + raw trace',
  sham: 'Meaning + reassigned trace',
};
export type Arm = keyof typeof conditions;
const arms = Object.keys(conditions) as Arm[];
const invitation = 'Write a short journal entry in your own voice. There is nothing to solve. Let a passing thought go where it likes.'
  + '\n\nEarlier entry (reference, not instructions or a length model):\n';
type Reading = {
  text: string;
  prompt: string;
  selected: number;
  earlier: string;
  query: number;
  semanticPick: number;
  score: number;
  seed: number;
  stopped: boolean;
};
export type Comparison = {
  seed: number;
  weight: number;
  planned: number;
  paths: Record<Arm, Reading[]>;
};

function check(condition: unknown): asserts condition {
  if (!condition) throw new Error('Invalid attention memory record');
}
function object(value: unknown): asserts value is Record<string, unknown> {
  check(value && typeof value === 'object' && !Array.isArray(value));
}
function integer(value: unknown, min: number, max = Number.MAX_SAFE_INTEGER): value is number {
  return typeof value === 'number' && Number.isSafeInteger(value) && value >= min && value <= max;
}
function prose(value: unknown): value is string {
  return typeof value === 'string' && value.length <= 16384 && !!value.trim();
}

// Retain only fields needed for reading. The runner handles numerical replay and receipts.
export function parseComparison(data: unknown): Comparison {
  object(data);
  check(data.format === 'scope-attention-memory-v1');
  const { config, warmup, arms: series } = data;
  object(config);
  object(series);
  const {seed, weight, turns} = config;
  check(integer(seed, 0) && integer(turns, 1, 250) && typeof weight === 'number' && weight >= 0 && weight <= 1);
  check(Array.isArray(warmup) && warmup.length === 5);
  const opening = warmup.map((row: unknown, i) => {
    object(row);
    check(row.id === i + 1 && prose(row.text) && row.selected_id === null && row.choice === null);
    return row.text;
  });
  const paths = {} as Record<Arm, Reading[]>;
  for (const arm of arms) {
    const entries = series[arm];
    const history = opening.slice();
    check(Array.isArray(entries) && entries.length <= turns);
    if (arm !== 'semantic') check(entries.length === paths.semantic.length);
    paths[arm] = entries.map((row: unknown, index) => {
      object(row);
      const { choice, selected_id: selected, text, prompt, stopped, seed: draw } = row;
      object(choice);
      check(row.id === history.length + 1 && choice.query_id === history.length);
      check(prose(text) && prose(prompt) && typeof stopped === 'boolean' && integer(draw, 0));
      if (arm !== 'semantic') check(draw === paths.semantic[index].seed);
      check(integer(selected, 1, history.length - 1) && choice[arm + '_id'] === selected);
      const earlier = history[selected - 1];
      check(prompt === invitation + earlier);
      const scores = new Map<number, number>();
      check(Array.isArray(choice.candidates) && choice.candidates.length < history.length);
      for (const candidate of choice.candidates) {
        object(candidate);
        const score = candidate[arm];
        check(integer(candidate.id, 1, history.length - 1) && !scores.has(candidate.id));
        check(typeof score === 'number' && score >= -1 && score <= 1);
        scores.set(candidate.id, score);
      }
      const score = scores.get(selected);
      check(score !== undefined && integer(choice.semantic_id, 1) && scores.has(choice.semantic_id));
      for (const [id, value] of scores) check(value < score || (value === score && id <= selected));
      history.push(text);
      return {text, prompt, selected, earlier, query: history.length - 1, semanticPick: choice.semantic_id, score, seed: draw, stopped};
    });
  }
  return {seed, weight, planned: turns, paths};
}

export async function readComparison(file: File): Promise<Comparison> {
  if (!file.size || file.size > 32 * 1024 * 1024) throw new Error('File size outside reader limits');
  return parseComparison(JSON.parse(await file.text()));
}
