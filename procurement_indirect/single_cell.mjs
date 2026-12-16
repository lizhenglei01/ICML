import {FileBlob, SpreadsheetFile} from '@oai/artifact-tool';
import fs from 'node:fs/promises';
import assert from 'node:assert/strict';
const [f, mode] = process.argv.slice(2);
const book = await SpreadsheetFile.importXlsx(await FileBlob.load(f));
const sheet = book.worksheets.getItem('到货验收');
const row = () => sheet.getRange('A14:D14').values[0];
assert.deepEqual(row(), ['delivery_batches-11','purchase_orders-01',12,mode==='verify'?91:86]);
if (mode==='change') {
  sheet.getRange('D14').values=[[91]];
  book.recalculate();
  await (await SpreadsheetFile.exportXlsx(book)).save('staging.xlsx');
}
console.log(JSON.stringify(row()));
const png=await book.render({sheetName:sheet.name,range:'A1:D16',scale:1,format:'png'});
await fs.writeFile(mode+'.png', new Uint8Array(await png.arrayBuffer()));
