// Where the built extension is, and the relay's address and token, which build.ts wrote there. EXTENSION_DIST names
// another build than dist/, as dev.ts makes.

import { join } from 'node:path';

export const DIST = process.env.EXTENSION_DIST ?? join(import.meta.dirname, 'dist');
export const { ADDRESS, TOKEN }: { ADDRESS: string, TOKEN: string } = await import(join(DIST, 'config.js'));
