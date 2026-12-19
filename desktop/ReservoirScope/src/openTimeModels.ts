import { invoke, isTauri } from '@tauri-apps/api/core';

/** One installed model, as the local server's inventory names it. */
export interface InstalledModel { name: string; digest: string | null; parameterSize: string | null; quantization: string | null; sizeBytes: string | null }
export interface InstalledModels { requestId: string; endpoint: string; models: InstalledModel[]; checkedAtMs: string }
export interface InstalledModelsApi { list(requestId: string, endpoint: string): Promise<InstalledModels> }
let serial = 0;
/**
 * Asks the loopback Ollama server which models are installed. It reads the inventory
 * only: no model is loaded, started or downloaded, and no text is generated.
 */
export const installedModelsApi: InstalledModelsApi = {
  list: (requestId, endpoint) => {
    if (!isTauri()) return Promise.reject(new Error('Open the desktop app to look for installed models.'));
    return invoke('list_local_models', { requestId, endpoint });
  },
};
export async function listInstalledModels(endpoint: string, api: InstalledModelsApi = installedModelsApi): Promise<InstalledModel[]> {
  const requestId = `model-inventory-${Date.now()}-${++serial}`;
  const result = await api.list(requestId, endpoint);
  if (result.requestId !== requestId || result.endpoint !== endpoint || !Array.isArray(result.models)
    || result.models.some(m => typeof m.name !== 'string' || !m.name || m.name !== m.name.trim())) throw new Error('The inventory response does not match this request.');
  return result.models;
}
export const modelLabel = (m: InstalledModel): string => [m.name, m.parameterSize, m.quantization].filter(Boolean).join(' · ');

/** True for common embedding-only models that cannot generate journal entries. */
export function isLikelyEmbeddingModel(name: string): boolean {
  const n = (name || '').trim().toLowerCase();
  if (!n) return false;
  return /(?:^|[-_:/])(embed|embedding|embeddings|bge|minilm|snowflake-arctic-embed|mxbai-embed|nomic-embed)(?:[-_:/0-9.]|$)/i.test(n);
}

/**
 * Picks the best default writing model from an Ollama inventory: skips embedding models,
 * prefers `gemma4:12b`, then `gemma4:31b`, then any `gemma4` writer, then the first
 * non-embedding model. Returns null if no non-embedding model is installed.
 */
export function pickPreferredWriterModel(models: InstalledModel[]): string | null {
  const writers = models.filter(m => !isLikelyEmbeddingModel(m.name));
  if (!writers.length) return null;
  const rank = (name: string): number => {
    const n = name.toLowerCase();
    if (n === 'gemma4:12b' || n.startsWith('gemma4:12b-')) return 0;
    if (n === 'gemma4:31b' || n.startsWith('gemma4:31b-')) return 1;
    if (n.startsWith('gemma4')) return 2;
    return 3;
  };
  return [...writers].sort((a, b) => rank(a.name) - rank(b.name))[0].name;
}
