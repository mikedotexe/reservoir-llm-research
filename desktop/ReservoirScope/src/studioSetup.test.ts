import { describe, expect, it } from 'vitest';
import { DEFAULT_OPEN_TIME, OPEN_TIME_ENDPOINT, openTimeConfig, openTimeError } from './openTime';
import { boundLoss, chooseWriter, forServer, initialChoices, isMetalEndpoint, METAL_ENDPOINT, startingPoint } from './studioSetup';

const model = 'gemma4-abliterated:31b';
const base = { ...DEFAULT_OPEN_TIME, model: 'gemma4:12b' };

describe('setup conditions', () => {
  it('treats a shortened continuous opening as continuous without inferring continuity on Ollama', () => {
    const c = { ...forServer(base, METAL_ENDPOINT), model, entries: 20 };
    expect(startingPoint(c)).toBe('torus-long-run');
    expect(startingPoint({ ...c, endpoint: OPEN_TIME_ENDPOINT })).toBeNull();
    expect(openTimeConfig(c).memoryForm).toEqual({ kind: 'none' });
    expect(openTimeConfig(c).openTimeReadings).toBeUndefined();
    expect(openTimeConfig(c).language.model).toBe(model);
  });
  it('keeps typed names per endpoint and never substitutes an unavailable model for a repeat run', () => {
    const writers = [model, 'nomic-embed-text'].map(name => ({ name, digest: null, sizeBytes: null, parameterSize: null, quantization: null }));
    const metal = forServer(base, METAL_ENDPOINT);
    expect(metal.model).toBe('');
    expect(chooseWriter(writers, metal)).toBe(model);
    expect(chooseWriter(writers, { ...metal, model: 'another-model' })).toBe('another-model');
    expect(forServer(base, OPEN_TIME_ENDPOINT, 'open-room').model).toBe(base.model);
    expect(forServer({ ...metal, model }, OPEN_TIME_ENDPOINT).model).toBe('');
    expect(chooseWriter(writers.slice(1), metal)).toBe('');
  });
  it('retains overrides on refresh and resets them for a fresh Continuous starting point', () => {
    const current = { ...forServer(base, METAL_ENDPOINT), model, turnEvery: 5, temperature: 0 };
    expect(forServer(current, METAL_ENDPOINT)).toEqual(current);
    expect(openTimeConfig(forServer(current, METAL_ENDPOINT, 'torus-long-run'))).toMatchObject({ turnEvery: 30, language: { model, temperature: 1 } });
    expect(openTimeConfig(forServer(current, OPEN_TIME_ENDPOINT))).toMatchObject({ turnEvery: 30, language: { temperature: .7 } });
  });
  it('bounds a shortened run and allows immediate fragments without deleting older settings', () => {
    const small = boundLoss({ ...base, entries: 5 });
    expect(small.lossAfterTurn).toBe(4);
    expect(openTimeError(small)).toBeNull();
    const shards = forServer(small, OPEN_TIME_ENDPOINT, 'stepping-away');
    expect(shards.lossAfterTurn).toBe(0);
    expect(boundLoss({ ...shards, loss: 'some' }).lossAfterTurn).toBe(1);
    expect(initialChoices(shards)).toEqual(shards);
    expect(base.lossAfterTurn).toBe(10);
  });
  it('recognizes only local addresses on the bundled port', () => {
    expect(isMetalEndpoint('http://[::1]:11435/')).toBe(true);
    expect(isMetalEndpoint('http://localhost:11435')).toBe(true);
    expect(isMetalEndpoint('http://localhost:114350')).toBe(false);
    expect(isMetalEndpoint('http://host:11435')).toBe(false);
    expect(initialChoices({ ...base, endpoint: METAL_ENDPOINT }).returns).toBe('none');
  });
});
