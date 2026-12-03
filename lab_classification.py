"""Espaços identificados na primeira coluna da imagem enviada pelo usuário."""
LAB_GROUPS={
 'Sala ambiente':[106,206,301,302,305,306,307,308,309,410,412],
 'Laboratório geral':[401,402,405,406,407,408,409,411],
 'Laboratório simples':[303,404],
}
def import_labs(connection):
 connection.execute('UPDATE labs SET capacity=30')
 for category,numbers in LAB_GROUPS.items():
  for number in numbers:
   name='Laboratório '+str(number)
   row=connection.execute('SELECT id FROM labs WHERE name=?',(name,)).fetchone()
   if row:connection.execute('UPDATE labs SET category=? WHERE id=?',(category,row['id']))
   else:connection.execute('INSERT INTO labs(name,capacity,category,abbreviation) VALUES(?,30,?,?)',(name,category,str(number)))
