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
