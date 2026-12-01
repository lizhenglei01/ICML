// Write the solver's submitted values into the supplied layout without inferring any fields.
import fs from 'node:fs/promises';
import path from 'node:path';
import { FileBlob, SpreadsheetFile } from '@oai/artifact-tool';

const desk = path.resolve(process.argv[2]);
const rows = JSON.parse(await fs.readFile(path.join(desk, 'register-values.json'), 'utf-8'));
const workbook = await SpreadsheetFile.importXlsx(await FileBlob.load(path.join(desk, 'template.xlsx')));
const sheet = workbook.worksheets.getItem('Register');
const sites = sheet.getRange('A2:A4').values.flat();
const fields = ['decision', 'quantity', 'action', 'owner', 'date', 'decision_evidence', 'action_evidence'];

function value(field, source) {
  if (Array.isArray(source)) return source.join(', ');
  if (field === 'date' && typeof source === 'string' && /^\d{4}-\d{2}-\d{2}$/.test(source)) {
    const date = new Date(source + 'T00:00:00Z');
    if (Number.isFinite(date.getTime()) && date.toISOString().slice(0, 10) === source) {
      return date.getTime() / 86_400_000 + 25_569;
    }
  }
  return source ?? null;
}

sheet.getRange('B2:H4').values = sites.map(site => fields.map(field => value(field, rows[site]?.[field])));
workbook.recalculate();
const file = await SpreadsheetFile.exportXlsx(workbook);
await file.save(path.join(desk, 'output.xlsx'));
