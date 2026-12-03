"""Native Excel form controls, without VBA or a local Excel runtime dependency.

The small template was authored with Excel. Only its control parts are reused;
all dates, limits and selected values come from the exported semester.
"""
from io import BytesIO
from pathlib import Path
from zipfile import ZipFile,ZIP_DEFLATED
import re


def add_day_controls(target,day_count,selected_index,index_column='Q',dates_column='R'):
    template=Path(__file__).with_name('excel_assets')/'navigation-controls.xlsx'
    with ZipFile(template) as source:
        parts={name:source.read(name).decode('utf-8') for name in source.namelist() if name.startswith(('xl/drawings/','xl/ctrlProps/'))}
        relations=source.read('xl/worksheets/_rels/sheet1.xml.rels')
        sheet=source.read('xl/worksheets/sheet1.xml').decode('utf-8')
        controls=sheet[sheet.index('<drawing '):sheet.index('</worksheet>')]
    for name,value in parts.items():
        value=value.replace('$R$1:$R$2',f'$R$1:$R${day_count}')
        value=value.replace('$Q$2',f'${index_column}$2').replace('$R$',f'${dates_column}$')
        if name.endswith('.vml'):
            value=re.sub(r'(<x:ClientData ObjectType="Spin">.*?<x:Max>)\d+(</x:Max>)',lambda m:m[1]+str(day_count)+m[2],value,flags=re.S)
            value=re.sub(r'(<x:ClientData ObjectType="Spin">.*?<x:Val>)\d+(</x:Val>)',lambda m:m[1]+str(selected_index)+m[2],value,flags=re.S)
            value=re.sub(r'(<x:Sel>)\d+(</x:Sel>)',lambda m:m[1]+str(selected_index)+m[2],value)
        elif 'ctrlProp1' in name:
            value=re.sub(r' max="\d+"',f' max="{day_count}"',value)
            value=re.sub(r' val="\d+"','',value).replace('objectType="Spin"',f'objectType="Spin" val="{selected_index}"')
        elif 'ctrlProp2' in name:value=re.sub(r' sel="\d+"',f' sel="{selected_index}"',value)
        parts[name]=value.encode('utf-8')
    raw=target.getvalue() if hasattr(target,'getvalue') else Path(target).read_bytes()
    output=BytesIO()
    with ZipFile(BytesIO(raw)) as original,ZipFile(output,'w',ZIP_DEFLATED) as result:
        assert not any(name in original.namelist() for name in parts),'Unexpected drawing collision'
        for item in original.infolist():
            value=original.read(item.filename)
            if item.filename=='xl/worksheets/sheet1.xml':
                text=value.decode('utf-8').replace('<worksheet ', '<worksheet xmlns:xdr="http://schemas.openxmlformats.org/drawingml/2006/spreadsheetDrawing" xmlns:x14="http://schemas.microsoft.com/office/spreadsheetml/2009/9/main" ' ,1)
                value=text.replace('</worksheet>',controls+'</worksheet>').encode('utf-8')
            elif item.filename=='[Content_Types].xml':
                text=value.decode('utf-8');extra='<Default Extension="vml" ContentType="application/vnd.openxmlformats-officedocument.vmlDrawing"/>'
                for name in parts:
                    if name.endswith('.xml'):extra+=f'<Override PartName="/{name}" ContentType="'+('application/vnd.ms-excel.controlproperties+xml' if '/ctrlProps/' in name else 'application/vnd.openxmlformats-officedocument.drawing+xml')+'"/>'
                value=text.replace('</Types>',extra+'</Types>').encode('utf-8')
            result.writestr(item,value)
        for name,value in parts.items():result.writestr(name,value)
        result.writestr('xl/worksheets/_rels/sheet1.xml.rels',relations)
    if hasattr(target,'getvalue'):target.seek(0);target.truncate();target.write(output.getvalue())
    else:Path(target).write_bytes(output.getvalue())
