"""Escrita nativa de navegação HYPERLINK, ausente no motor de planilhas usado na análise."""
from datetime import date,timedelta
import re
import xlsxwriter
from lab_types import default_lab_abbreviation

LAB_COLUMNS=[3,4,5,6,7,8,12,13,14,15,16]
GENERAL_COLUMNS=[4,5,6,7,8,9,11,12,13,14,15]
WEEKDAYS=['segunda-feira','terça-feira','quarta-feira','quinta-feira','sexta-feira','sábado','domingo']


def write_workbook(data,path):
    periods=data.get('slot_periods') or ['Manhã' if int(name[:2])<13 else 'Tarde' if int(name[:2])<18 else 'Noite' for name in data['slots']]
    columns=[]
    for group_index,period in enumerate(('Manhã','Tarde','Noite')):
        entries=[{'id':index+1,'name':name,'period':period} for index,name in enumerate(data['slots']) if periods[index]==period]
        if not entries:entries=[{'id':None,'name':period.upper(),'period':period}]
        columns.extend({**entry,'start':group_index>0 and index==0} for index,entry in enumerate(entries))
    LAB_COLUMNS=[index+3 for index,column in enumerate(columns) if column['id']]
    GENERAL_COLUMNS=[index+4 for index,column in enumerate(columns) if column['id']]
    lab_end=2+len(columns)
    general_end=3+len(columns)
    index_column=max(16,general_end+2)
    dates_column=index_column+1
    index_letter=xlsxwriter.utility.xl_col_to_name(index_column)
    dates_letter=xlsxwriter.utility.xl_col_to_name(dates_column)
    workbook=xlsxwriter.Workbook(path,{'strings_to_formulas':False,'strings_to_urls':False})
    workbook.set_properties({'title':'Reservas de laboratórios — '+data['semester']['name'],'author':'CDTI','comments':'Exportação do sistema de reservas de laboratórios.'})
    workbook.set_calc_mode('auto')
    styles={}
    def fmt(**kwargs):
        settings={'font_name':'Calibri','font_size':8,'font_color':'#111111','align':'center','valign':'vcenter','text_wrap':True,**kwargs}
        key=tuple(sorted(settings.items()))
        if key not in styles:styles[key]=workbook.add_format(settings)
        return styles[key]
    def grid(**kwargs):return fmt(border=1,border_color='#9DA6AE',**kwargs)
    def period_grid(descriptor,**kwargs):
        return grid(**kwargs,**({'left':2,'left_color':'#E53935'} if descriptor['start'] else {}))
    grid_header=grid(bold=True,font_size=10,bg_color='#111111',font_color='#FFFFFF')
    orange=fmt(bg_color='#F8CBAD')
    date_format=lambda color:grid(num_format='dd/mm/yyyy',bg_color=color,font_size=10)
    def serial(day):return (date.fromisoformat(day)-date(1899,12,30)).days
    def color(lab):return lab.get('display_color') or '#FFFFFF'
    def lab_label(entry):
        lab=entry['lab']
        return lab.get('abbreviation') or default_lab_abbreviation(lab['name'])
    def quote(name):return "'"+name.replace("'","''")+"'"
    general=workbook.add_worksheet('Geral');general.hide_gridlines(2);general.set_zoom(60)
    names={'geral','semanal'};sheets=[];last=len(data['days'])+3
    for entry in data['labs']:
        base=re.sub(r'[\[\]:*?/\\]',' ',re.sub(r'^Laboratório\s+','',entry['lab']['name'],flags=re.I)).strip().strip("'")[:31] or 'Laboratório'
        name=base;suffix=1
        while name.casefold() in names:name=base[:26]+' '+str(suffix);suffix+=1
        names.add(name.casefold());sheet=workbook.add_worksheet(name);sheets.append((entry,sheet,name))
    weekly=workbook.add_worksheet('Semanal');weekly.hide_gridlines(2)
    for lab_index,(entry,sheet,name) in enumerate(sheets):
        sheet.hide_gridlines(2);sheet.set_zoom(65);sheet.freeze_panes(3,3);sheet.set_landscape();sheet.fit_to_pages(1,0);sheet.repeat_rows(0,2);sheet.print_area(0,0,last-1,lab_end)
        sheet.set_column('A:A',17);sheet.set_column('B:B',13);sheet.set_column('C:C',2)
        for column in LAB_COLUMNS:sheet.set_column(column,column,31)
        sheet.set_row(0,21);sheet.set_row(1,21);sheet.set_row(2,25)
        for column in range(lab_end+1):sheet.write_blank(0,column,None,grid_header);sheet.write_blank(2,column,None,grid_header)
        title_style=grid(bold=True,font_size=14,bg_color='#111111',font_color=color(entry['lab']))
        sheet.merge_range('A1:B1','',title_style)
        sheet.write_string('A1',lab_label(entry),title_style)
        for period in ('Manhã','Tarde','Noite'):
            indices=[index+3 for index,column in enumerate(columns) if column['period']==period]
            style=period_grid(columns[indices[0]-3],**{'bold':True,'bg_color':'#111111','font_color':'#FFFFFF'})
            if len(indices)>1:sheet.merge_range(0,indices[0],0,indices[-1],period.upper(),style)
            else:sheet.write(0,indices[0],period.upper(),style)
        sheet.merge_range('A2:C2','',fmt(font_size=9));sheet.write_url('A2',"internal:'Geral'!D2",fmt(font_size=9,font_color='#12675F'),'Voltar à aba Geral')
        sheet.write('D2',data['semester']['name'],fmt(font_size=10));sheet.write('A3','Dia da semana',grid_header);sheet.write('B3','Data',grid_header)
        for index,column in enumerate(columns,3):
            sheet.set_column(index,index,31 if column['id'] else 9)
            sheet.write(2,index,column['name'].replace('–',' às '),period_grid(column,bold=True,bg_color='#111111',font_color='#FFFFFF'))
        bookings={}
        for booking in entry['bookings']:
            key=(booking['date'],booking['slot']);previous=bookings.get(key)
            bookings[key]={**booking,'label':previous['label']+'\n'+booking['label'] if previous else booking['label'],'special':bool(previous and previous['special']) or booking['special']}
        entry['_bookings']=bookings
        hidden_start=lab_end+3
        sheet.set_column(hidden_start,hidden_start+len(data['slots'])-1,None,None,{'hidden':True})
        entry['_special_ranges']={}
        for slot in range(1,len(data['slots'])+1):
            flag_column=xlsxwriter.utility.xl_col_to_name(hidden_start+slot-1)
            flag_name=f'_Special_{lab_index}_{slot}'
            workbook.define_name(flag_name,f'={quote(name)}!${flag_column}$4:${flag_column}${last}')
            entry['_special_ranges'][slot]=flag_name
        for index,day in enumerate(data['days']):
            row=index+3;shade='#E7E7E7' if index%2 else '#FFFFFF';sheet.set_row(row,32)
            for index,column in enumerate(columns,3):sheet.write_blank(row,index,None,period_grid(column,bg_color=shade))
            sheet.write(row,0,WEEKDAYS[date.fromisoformat(day).weekday()],grid(bg_color=shade,font_size=9))
            sheet.write_number(row,1,serial(day),date_format(shade))
            for slot,column in enumerate(LAB_COLUMNS,1):
                booking=bookings.get((day,slot))
                if booking:
                    start=columns[column-3]['start']
                    sheet.write_string(row,column,booking['label'],grid(bg_color='#F8CBAD' if booking['special'] else shade,left=2,left_color='#E53935' if start else '#E88A1A' if booking['special'] else '#14835E'))
                    if booking['special']:sheet.write_number(row,hidden_start+slot-1,1)
    general.set_column('A:C',2);general.set_column('D:D',15)
    for column in GENERAL_COLUMNS:general.set_column(column,column,31)
    general.set_row(0,24);general.set_row(1,29);general.freeze_panes(2,4);general.set_landscape();general.fit_to_pages(1,1);general.print_area(0,3,len(sheets)+1,general_end)
    general.write('D1',data['semester']['name'],fmt(font_size=10,bold=True))
    general.merge_range(0,4,0,general_end,'Use as setas ou selecione a data. Clique em uma célula para abrir o laboratório no dia e horário correspondentes.',fmt(font_size=10,align='left'))
    for column in range(3,general_end+1):general.write_blank(1,column,None,grid_header)
    day_index=data['days'].index(data['selectedDay'])+1
    general.set_column(index_column,dates_column,None,None,{'hidden':True})
    general.write_number(1,index_column,day_index)
    for index,day in enumerate(data['days']):general.write_string(index,dates_column,date.fromisoformat(day).strftime('%d/%m/%Y'))
    general.write_formula('D2',f'={serial(data["days"][0])}+${index_letter}$2-1',grid(num_format='dd/mm/yyyy',font_size=10,bold=True,bg_color='#FFF2CC'),serial(data['selectedDay']))
    workbook.define_name('DatasDoSemestre',f'={quote(sheets[0][2])}!$B$4:$B${last}')
    for index,column in enumerate(columns,4):
        general.set_column(index,index,31 if column['id'] else 9)
        general.write(1,index,column['name'].replace('–',' às '),period_grid(column,bold=True,bg_color='#111111',font_color='#FFFFFF'))
    for index,(entry,sheet,name) in enumerate(sheets):
        row=index+2;sheet_ref=quote(name);shade='#E7E7E7' if index%2 else '#FFFFFF';general.set_row(row,36)
        for index,column in enumerate(columns,4):general.write_blank(row,index,None,period_grid(column,bg_color=shade))
        label=lab_label(entry)
        general.write_formula(row,3,f'=HYPERLINK("#{sheet_ref}!B"&(MATCH($D$2,{sheet_ref}!$B$4:$B${last},0)+3),"{label.replace(chr(34),chr(34)*2)}")',grid(font_size=12,bold=True,bg_color='#111111',font_color=color(entry['lab'])),label)
        for slot,column in enumerate(GENERAL_COLUMNS,1):
            lab_column=xlsxwriter.utility.xl_col_to_name(LAB_COLUMNS[slot-1]);lookup=f'INDEX({sheet_ref}!${lab_column}$4:${lab_column}${last},MATCH($D$2,{sheet_ref}!$B$4:$B${last},0))'
            formula=f'=HYPERLINK("#{sheet_ref}!{lab_column}"&(MATCH($D$2,{sheet_ref}!$B$4:$B${last},0)+3),IF({lookup}="","—",{lookup}))'
            label=entry['_bookings'].get((data['selectedDay'],slot),{}).get('label','—')
            general.write_formula(row,column,formula,period_grid(columns[column-4],bg_color=shade),label)
            general.conditional_format(row,column,row,column,{'type':'formula','criteria':f'=INDEX({entry["_special_ranges"][slot]},MATCH($D$2,DatasDoSemestre,0))=1','format':orange})
    # The reference's weekly view repeats the lab list for morning and night.
    week_start=date.fromisoformat(data['selectedDay']);week_start-=timedelta(days=week_start.weekday())
    first=date.fromisoformat(data['days'][0]);first-=timedelta(days=first.weekday())
    end=date.fromisoformat(data['days'][-1]);end-=timedelta(days=end.weekday())
    weekly.set_zoom(60);weekly.freeze_panes(2,2);weekly.set_landscape();weekly.fit_to_pages(1,0)
    weekly.set_column('A:A',2);weekly.set_column('B:B',17)
    week_columns=[index+2 for index,column in enumerate(columns) if column['id']]
    for column in week_columns:weekly.set_column(column,column,31)
    weekly.set_row(0,24);weekly.write('B1',data['semester']['name'],fmt(bold=True,font_size=10))
    weekly.merge_range(0,2,0,1+len(columns),'Em B2, informe a segunda-feira da semana. Clique em uma reserva para abrir o laboratório.',fmt(font_size=10,align='left'))
    weekly.data_validation('B2',{'validate':'custom','value':f'AND(ISNUMBER(B2),WEEKDAY(B2,2)=1,B2>={serial(first.isoformat())},B2<={serial(end.isoformat())})','ignore_blank':False,'error_type':'stop','error_title':'Semana inválida','error_message':'Informe a segunda-feira de uma semana deste semestre.','input_title':'Semana da consulta','input_message':'Digite a data da segunda-feira da semana desejada.'})
    block=len(sheets)+2
    for offset in range(7):
        top=1+offset*block;day=(week_start+timedelta(days=offset)).isoformat();reference=f'$B${top+1}'
        weekly.set_row(top,28)
        for index,column in enumerate(columns,2):
            weekly.set_column(index,index,31 if column['id'] else 9)
            weekly.write(top,index,column['name'].replace('–',' às '),period_grid(column,bold=True,bg_color='#111111',font_color='#FFFFFF'))
        date_style=grid(num_format='ddd dd/mm/yyyy',font_size=9,bold=True,bg_color='#FFF2CC' if offset==0 else '#111111',font_color='#111111' if offset==0 else '#FFFFFF')
        if offset==0:weekly.write_number(top,1,serial(day),date_style)
        else:weekly.write_formula(top,1,f'=$B$2+{offset}',date_style,serial(day))
        for index,(entry,sheet,name) in enumerate(sheets):
            row=top+index+1;shade='#E7E7E7' if index%2 else '#FFFFFF';weekly.set_row(row,36);sheet_ref=quote(name)
            weekly.write_string(row,1,lab_label(entry),grid(font_size=12,bold=True,bg_color='#111111',font_color=color(entry['lab'])))
            for index,column in enumerate(columns,2):weekly.write_blank(row,index,None,period_grid(column,bg_color=shade))
            for slot,column in enumerate(week_columns,1):
                lab_column=xlsxwriter.utility.xl_col_to_name(LAB_COLUMNS[slot-1]);lookup=f'INDEX({sheet_ref}!${lab_column}$4:${lab_column}${last},MATCH({reference},{sheet_ref}!$B$4:$B${last},0))'
                target=f'HYPERLINK("#{sheet_ref}!{lab_column}"&(MATCH({reference},{sheet_ref}!$B$4:$B${last},0)+3),IF({lookup}="","—",{lookup}))'
                formula=f'=IF(OR({reference}<{serial(data["days"][0])},{reference}>{serial(data["days"][-1])}),"",{target})'
                label=entry['_bookings'].get((day,slot),{}).get('label','—') if day in data['days'] else ''
                weekly.write_formula(row,column,formula,period_grid(columns[column-2],bg_color=shade),label)
                weekly.conditional_format(row,column,row,column,{'type':'formula','criteria':f'=IFERROR(INDEX({entry["_special_ranges"][slot]},MATCH({reference},DatasDoSemestre,0))=1,FALSE)','format':orange})
    weekly.print_area(0,1,1+7*block-2,1+len(columns))
    workbook.close()
    from excel_controls import add_day_controls
    add_day_controls(path,len(data['days']),day_index,index_letter,dates_letter)
