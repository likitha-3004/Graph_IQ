// Regenerate the frontend API contract from the backend OpenAPI document.
//
//   npm run sync:api                     # reads ../backend/openapi.json
//   npm run sync:api -- path/to/openapi.json
//
// Writes:
//   app/lib/api-schema.ts    TypeScript types (openapi-typescript)
//   app/lib/api-schemas.json JSON Schemas of every response model, used at runtime
//                            by app/lib/validate.ts to reject malformed responses
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import openapiTS, { astToString } from 'openapi-typescript';

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const specPath = path.resolve(root, process.argv[2] ?? '../backend/openapi.json');
const spec = JSON.parse(fs.readFileSync(specPath, 'utf8'));

const ast = await openapiTS(spec);
fs.writeFileSync(path.join(root, 'app/lib/api-schema.ts'), astToString(ast));

const DROP = new Set(['title', 'description', 'examples', 'example', 'default', 'format']);
function strip(node) {
  if (Array.isArray(node)) return node.map(strip);
  if (node && typeof node === 'object') {
    const out = {};
    for (const [k, v] of Object.entries(node)) {
      if (DROP.has(k) && typeof v !== 'object') continue;
      if (k === 'examples' || k === 'example') continue;
      // inside "properties" every key is a field name, never a keyword
      out[k] = k === 'properties' ? Object.fromEntries(Object.entries(v).map(([f, s]) => [f, strip(s)])) : strip(v);
    }
    return out;
  }
  return node;
}
const schemas = strip(spec.components.schemas);
fs.writeFileSync(
  path.join(root, 'app/lib/api-schemas.json'),
  JSON.stringify({ apiVersion: spec.info?.version ?? 'unknown', schemas }) + '\n',
);
console.log(`[sync-api] ${Object.keys(schemas).length} schemas from ${specPath} (API ${spec.info?.version})`);
