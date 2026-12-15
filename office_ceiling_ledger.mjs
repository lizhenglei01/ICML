// Build just the two new native schedules. The host renderer retains its original four tabs.
import fs from 'node:fs/promises';
import { Workbook, SpreadsheetFile } from '@oai/artifact-tool';
const { series, keys, note, caption } = JSON.parse(await fs.readFile('ledger.json','utf8'));
const title = (sheet, label, end) => {
  sheet.showGridLines = false;
  sheet.getRange('A1:A3').format.columnWidth = 2.83;
  sheet.getRange('B2:'+end+'2').merge();
  sheet.getRange('B2').values=[[label]];
  sheet.getRange('B2:'+end+'2').format = {font:{bold:true,size:12,color:'#183B52'},rowHeight:26,verticalAlignment:'center'};
  sheet.getRange('B3').values=[[sheet.name]];
};
function header(range){
  range.format={fill:'#214559', font:{color:'#FFFFFF',bold:true,size:10},
    horizontalAlignment:'center',verticalAlignment:'center',rowHeight:23};
}
for (let n=0;n<=series.length;++n) {
  const wb=Workbook.create();
  const sheet=wb.worksheets.add('工时流水');
  const rec=wb.worksheets.add('凭据补录');
  title(sheet,'复核工时结算（小时）','F');
  title(rec,caption,'E');
  const t=n+7, marker=n>=3?'G':'H';
  for (const col of 'BCDEFGH') sheet.getRange(col+'3').format.columnWidth=col==='B'?24:18;
  sheet.getRange('B5:F5').values=[['结算单号','发布图数','常规预留','占用净变动','累计占用']];
  header(sheet.getRange('B5:F5'));
  if(n<3) sheet.getRange('G5').values=[['临记（停用后删）']];
  sheet.getRange('E3').values=[['本期占用']];
  sheet.getRange(marker+'3').formulas=[['=F'+t]];
  sheet.getRange('B6:E'+(t-1)).values=[['期初',0,0,0]].concat(series.slice(0,n).map(d=>[d.raw.id,d.count,d.reserve,d.delta]));
  sheet.getRange('B6:F'+(t-1)).format={font:{size:10,color:'#173047'},verticalAlignment:'center',rowHeight:19};
  sheet.getRange('F6').formulas=[['=E6']];
  for(let i=7;i<t;++i)sheet.getRange('F'+i).formulas=[['=F'+(i-1)+'+E'+i]];
  sheet.getRange('B'+t).values=[['结算合计']];
  sheet.getRange('E'+t+':F'+t).formulas=[['=SUM(E6:E'+(t-1)+')','=F'+(t-1)]];
  sheet.getRange('B'+t+':F'+t).format={fill:'#E2EEF3',font:{bold:true,color:'#153346',size:10},rowHeight:21};
  sheet.dataValidations.add({range:'C6:C'+(t-1),rule:{type:'whole',operator:'between',formula1:0,formula2:12}});
  sheet.getRange('E6:E'+(t-1)).conditionalFormats.add('cellIs',{operator:'lessThan',formula:0,format:{font:{bold:true,color:'#9B2D27'}}});
  rec.getRange('B3:E3').format.columnWidth=27;
  rec.getRange('B5:C5').values=[['复核凭据','补录状态']];
  header(rec.getRange('B5:C5'));
  rec.getRange('B6:C11').values=keys.map(k=>[k,series.slice(0,n).reduce((acc,d)=>Object.hasOwn(d.raw.review??{},k)?d.raw.review[k]:acc,null)]);
  rec.getRange('C6:C11').dataValidation={rule:{type:'list',values:['核可','待核']}};
  rec.getRange('B6:C11').format={font:{size:10,color:'#173047'},verticalAlignment:'center',rowHeight:20};
  wb.notes.add({id:'review-note',target:{cell:{sheetName:rec.name,sheetId:rec.sheetId,address:'C5'}},authorId:'',createdAt:'',body:{plainText:note}});
  wb.recalculate();
  if(n===0||n===3||n===series.length) {
    for(const [name,range] of [['工时流水','A1:H'+t],['凭据补录','A1:E12']]){
      const b=await wb.render({sheetName:name,range,scale:1,format:'png'});
      await fs.writeFile(name+n+'.png',new Uint8Array(await b.arrayBuffer()));
    }
  }
  const output=await SpreadsheetFile.exportXlsx(wb);
  await output.save('form'+n+'.xlsx');
}
