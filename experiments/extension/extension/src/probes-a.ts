// What the tests of group A ask of the extension (../../tests/a.ts), each name starting with a.

export const probes: { [name: string]: (request: any) => Promise<unknown> } = {};
