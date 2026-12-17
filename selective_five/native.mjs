import fs from "node:fs/promises";
import {Workbook,SpreadsheetFile,Presentation,PresentationFile} from "@oai/artifact-tool";
const {title,keys,amounts,tables,record,label,unit,subject} = JSON.parse(await fs.readFile("spec.json","utf8"));
const wb=Workbook.create();
const ink="#193750",green="#176655",white="#FFFFFF";
function band(r,fill,color,bold,height,size){
  r.format={fill,font:{name:"Noto Sans CJK SC",size,bold,color},rowHeight:height,verticalAlignment:"center",horizontalAlignment:"center"};
}
for(const [name,caption,head,width,values] of tables){
  const s=wb.worksheets.add(name); s.showGridLines=false;
  const last="ABCDEFGH"[head.length-1];
  width.forEach((w,k)=>s.getRange("ABCDEFGH"[k]+"3").format.columnWidth=w);
  const h=s.getRange("A1:"+last+"1"); h.merge();
  s.getRange("A1").values=[[caption]];band(h,ink,white,true,38,14);
  const th=s.getRange("A3:"+last+"3"); th.values=[head];band(th,green,white,true,29,11);
  const body=s.getRange("A4:"+last+(3+values.length));body.values=values;
  for(let i=0;i<values.length;i++){
    const num=i+4;
    band(s.getRange("A"+num+":"+last+num), i%2?"#F2F7F9":"#E5EFF2",ink,false,29,11);
  }
  if(name==="执行单"){
    s.getRange("A10").values=[["合计"]];
    s.getRange("C10").formulas=[["=SUM(C4:C9)"]];
    band(s.getRange("A10:D10"),"#CEE6E0",ink,true,30,12);
  }
}
wb.recalculate();
await (await SpreadsheetFile.exportXlsx(wb)).save("review.xlsx");
const ppt=Presentation.create({slideSize:{width:1280,height:720}});
const s=ppt.slides.add();
function text(name,txt,y,size,bold=false,color=ink){
  const sh=s.shapes.add({name,geometry:"textbox",position:{left:58,top:y,width:1170,height:size*1.5+12},fill:"none",line:{fill:"none",width:0}});
  sh.text=txt; sh.text.style={typeface:"Noto Sans CJK SC",fontSize:size,bold,color,wrap:"none",verticalAlignment:"middle"};
}
text("Heading",title+"  /  "+label+"（"+unit+"）",26,36,true);
text("Source","复核处签发记录",107,21,true,green);
text("Claim",record,149,26);
s.charts.add("bar",{position:{left:46,top:240,width:705,height:359},categories:keys,
 series:[{name:label,categories:keys,values:amounts,fill:green}],hasLegend:false,barOptions:{direction:"bar",grouping:"clustered"}});
const tab=s.tables.add({rows:7,columns:2,left:792,top:232,width:420,height:378,columnWidths:[192,228],values:[[subject,label],...keys.map((k,i)=>[k,String(amounts[i])])]});
for(let i=0;i<7;i++) for(let j=0;j<2;j++){
 const c=tab.getCell(i,j);
 c.fill=i===0?green:i%2?"#F0F5F6":"#E4EFF1";
 c.text.style={fontSize:20,bold:i===0,color:i===0?white:ink,alignment:"center"};
}
text("Footer","本期执行登记     /     未登记的数值暂列为零。已结事项沿用原值。",642,19,false,green);
await (await PresentationFile.exportPptx(ppt)).save("briefing.pptx");
const x=Workbook.create(),s2=x.worksheets.add("Chart Data");
s2.getRange("A1:B7").values=[[subject,label],...keys.map((k,i)=>[k,amounts[i]])];
s2.getRange("A1:B7").format.columnWidth=24;
await (await SpreadsheetFile.exportXlsx(x)).save("values.xlsx");
