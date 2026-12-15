// Every rule: each .ts file here but this one exports `rule`. A new rule is a new file.
import { readdirSync } from 'node:fs';
import type { Rule } from '../recording.ts';

const files = readdirSync(import.meta.dirname).filter((f) => f.endsWith('.ts') && f !== 'index.ts').sort();
export const RULES: Rule[] = await Promise.all(files.map(async (f) => (await import(`./${f}`)).rule));
