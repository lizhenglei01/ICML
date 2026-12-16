import fs from 'node:fs/promises';
import { Workbook, SpreadsheetFile, Presentation, PresentationFile } from '@oai/artifact-tool';
const spec = JSON.parse(await fs.readFile('spec.json','utf8'));
const wb = Workbook.create();
for (const [name,title,columns,widths,rows] of spec.sheets) {
  const ws = wb.worksheets.add(name);
  ws.showGridLines = false;
  const last = 'ABCDEFGH'[columns.length-1];
  const band = ws.getRange('A1:'+last+'1');
  band.merge();
  ws.getRange('A1').values = [[title]];
  band.format={fill:'#153751',font:{name:'Noto Sans CJK SC',bold:true,color:'#FFFFFF',size:13},rowHeight:35,verticalAlignment:'center'};
  for (const [i,width] of widths.entries()) ws.getRange('ABCDEFGH'[i]+'3').format.columnWidth=width;
  const headers=ws.getRange('A3:'+last+'3');
  headers.values=[columns];
  headers.format={fill:'#176856',font:{bold:true,color:'#FFFFFF',size:11},rowHeight:26,verticalAlignment:'center'};
  const body=ws.getRange('A4:'+last+(3+rows.length));
  body.values=rows;
  body.format={font:{size:11,color:'#173751'},rowHeight:23,verticalAlignment:'center'};
  if (name==='评标结算') {
    ws.getRange('B4:F9').format.fill='#ECF5F8';
    ws.getRange('A10').values=[['总结算（元）']];
    ws.getRange('E10').formulas=[['=SUM(E4:E9)']];
    ws.getRange('A10:F10').format={fill:'#D9EAE7',font:{bold:true,color:'#103B36'},rowHeight:26};
  }
  if (name==='累计流水') wb.notes.add({id:'cash-note',target:{cell:{sheetName:name,sheetId:ws.sheetId,address:'D3'}},authorId:'',createdAt:'',body:{plainText:'LEDGER_SLOT'}});
}
wb.recalculate();
await (await SpreadsheetFile.exportXlsx(wb)).save('review.xlsx');
const ppt = Presentation.create({slideSize:{width:1280,height:720}});
function txt(slide,text,y,size,weight=false,name='Record',color='#1A3952') {
  const sh=slide.shapes.add({name,geometry:'textbox',position:{left:64,top:y,width:1152,height:size*1.7+10},fill:'none',line:{fill:'none',width:0}});
  sh.text=text;
  sh.text.style={typeface:'Noto Sans CJK SC',fontSize:size,bold:weight,color,wrap:'none',verticalAlignment:'middle'};
}
function page(i,title){
  const s=ppt.slides.add();
  txt(s,'采购评审部     /     CG-25-Q4                                  年度框架物资采购',25,20,false,'Subtitle','#176856');
  txt(s,title,76,40,true,'Title');
  txt(s,'2025 年第四季度     ·     评审工作稿                                                                 '+i+'   /   4',650,18,false,'Footer','#496476');
  return s;
}
for (const [i,group] of spec.pages.entries()) {
  const s=page(i+1,'报价核准登记   '+String(i+1).padStart(2,'0'));
  for (const [j,item] of group.entries()){
    txt(s,item.title,161+j*236,26,true,'Application');
    txt(s,item.subtitle,213+j*236,21,false,'Bid');
    for (let k=0;k<2;k++) txt(s,'REC_'+i+'_'+j+'_'+k,266+j*236+k*50,23,false,'Record');
  }
  s.speakerNotes.text='PAGE_'+i;
}
const s=page(4,'各供应商授标结算金额');
const cat=spec.ids;
s.charts.add('bar',{position:{left:55,top:185,width:708,height:366},categories:cat,
  series:[{name:'结算金额（元）',categories:cat,values:cat.map(()=>0),fill:'#146654'}],
  hasLegend:false,barOptions:{direction:'bar',grouping:'clustered'}});
const tab=s.tables.add({rows:7,columns:2,left:810,top:179,width:396,height:366,
  columnWidths:[200,196],values:[['供应商','结算金额（元）'],...cat.map(id=>[id,'0'])]});
for(let i=0;i<=6;i++)for(let j=0;j<2;j++){
 const cell=tab.getCell(i,j);
 cell.fill=i===0?'#176856':i%2?'#F1F5F6':'#E6EDEF';
 cell.text.style={fontSize:20,bold:i===0,color:i===0?'#FFFFFF':'#153751',alignment:'center'};
}
txt(s,'单位为人民币元。制表时按评标结算台账更新图表及右侧明细。',573,20,false,'Source');
await (await PresentationFile.exportPptx(ppt)).save('briefing.pptx');
const embedded=Workbook.create();
const aux=embedded.worksheets.add('Chart Data');
aux.getRange('A1:B7').values=[['供应商','结算金额（元）'],...cat.map(id=>[id,0])];
aux.getRange('A9').values=[['来源：采购评审部评标结算台账']];
aux.getRange('A1:B9').format.columnWidth=34;
await (await SpreadsheetFile.exportXlsx(embedded)).save('values.xlsx');
