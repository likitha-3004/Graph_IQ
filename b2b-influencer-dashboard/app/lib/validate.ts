/**
 * Runtime validation of API responses against the backend's JSON Schemas.
 *
 * The schemas in api-schemas.json are generated from the FastAPI OpenAPI document
 * (npm run sync:api), the same source as the TypeScript types in api-schema.ts, so
 * the compile-time types and the runtime check cannot drift apart.
 *
 * Checked: required fields, primitive types (integer vs number), const, enum,
 * anyOf/oneOf, arrays (items / prefixItems), nested $ref objects and typed maps
 * (additionalProperties with a schema). Unknown extra fields are tolerated so a
 * newer backend that adds fields does not break an older frontend.
 */
import schemaFile from './api-schemas.json';

type JsonSchema = {
  $ref?: string;
  type?: string | string[];
  const?: unknown;
  enum?: unknown[];
  anyOf?: JsonSchema[];
  oneOf?: JsonSchema[];
  allOf?: JsonSchema[];
  items?: JsonSchema | false;
  prefixItems?: JsonSchema[];
  properties?: Record<string, JsonSchema>;
  required?: string[];
  additionalProperties?: boolean | JsonSchema;
};

const SCHEMAS = (schemaFile as unknown as { schemas: Record<string, JsonSchema> }).schemas;
export const API_SCHEMA_VERSION = (schemaFile as unknown as { apiVersion: string }).apiVersion;
export type SchemaName = keyof typeof SCHEMAS & string;

export class SchemaError extends Error {
  constructor(public schema: string, public problems: string[]) {
    super(`Response did not match ${schema}: ${problems.slice(0, 3).join('; ')}`);
  }
}

function typeOk(t: string, v: unknown): boolean {
  switch (t) {
    case 'string': return typeof v === 'string';
    case 'number': return typeof v === 'number' && Number.isFinite(v);
    case 'integer': return typeof v === 'number' && Number.isInteger(v);
    case 'boolean': return typeof v === 'boolean';
    case 'null': return v === null;
    case 'array': return Array.isArray(v);
    case 'object': return typeof v === 'object' && v !== null && !Array.isArray(v);
    default: return true;
  }
}

function check(s: JsonSchema, v: unknown, at: string, out: string[], depth: number): void {
  if (out.length > 10 || depth > 40) return;
  if (s.$ref) {
    const name = s.$ref.split('/').pop() as string;
    const target = SCHEMAS[name];
    if (!target) { out.push(`${at}: unknown schema ${name}`); return; }
    check(target, v, at, out, depth + 1);
    return;
  }
  const alts = s.anyOf ?? s.oneOf;
  if (alts) {
    for (const alt of alts) {
      const probe: string[] = [];
      check(alt, v, at, probe, depth + 1);
      if (probe.length === 0) return;
    }
    out.push(`${at}: matches none of ${alts.length} alternatives`);
    return;
  }
  if (s.allOf) {
    for (const part of s.allOf) check(part, v, at, out, depth + 1);
    return;
  }
  if ('const' in s && v !== s.const) { out.push(`${at}: expected ${JSON.stringify(s.const)}`); return; }
  if (s.enum && !s.enum.some((e) => e === v)) { out.push(`${at}: not one of ${s.enum.join(', ')}`); return; }
  if (s.type) {
    const types = Array.isArray(s.type) ? s.type : [s.type];
    if (!types.some((t) => typeOk(t, v))) {
      out.push(`${at}: expected ${types.join('|')}, got ${v === null ? 'null' : Array.isArray(v) ? 'array' : typeof v}`);
      return;
    }
  }
  if (Array.isArray(v)) {
    if (s.prefixItems) s.prefixItems.forEach((p, i) => i < v.length && check(p, v[i], `${at}[${i}]`, out, depth + 1));
    if (s.items) v.forEach((x, i) => check(s.items as JsonSchema, x, `${at}[${i}]`, out, depth + 1));
    return;
  }
  if (typeof v === 'object' && v !== null) {
    const obj = v as Record<string, unknown>;
    for (const r of s.required ?? []) if (!(r in obj)) out.push(`${at}.${r}: missing`);
    for (const [k, ps] of Object.entries(s.properties ?? {})) {
      if (k in obj) check(ps, obj[k], `${at}.${k}`, out, depth + 1);
    }
    if (s.additionalProperties && typeof s.additionalProperties === 'object') {
      for (const [k, x] of Object.entries(obj)) {
        if (!(s.properties && k in s.properties)) check(s.additionalProperties, x, `${at}.${k}`, out, depth + 1);
      }
    }
  }
}

/** Throws SchemaError unless `value` matches the named response schema. */
export function validateResponse<T>(schema: SchemaName, value: unknown): T {
  const target = SCHEMAS[schema];
  if (!target) throw new SchemaError(schema, [`schema ${schema} is not in api-schemas.json`]);
  const problems: string[] = [];
  check(target, value, '$', problems, 0);
  if (problems.length) throw new SchemaError(schema, problems);
  return value as T;
}

export function hasSchema(name: string): boolean {
  return name in SCHEMAS;
}
