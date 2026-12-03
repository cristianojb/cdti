# Guia de uso e regras

[Voltar ao README](../README.md)

## Perfis de acesso

| Perfil | Acesso principal |
| --- | --- |
| Administrador | Gestão global, usuários, reservas, semestres, backup, espaços, tipos e cofres |
| Técnico | Gestão operacional de espaços, cursos, disciplinas, reservas e usuários permitidos; cofres e consulta de semestres |
| Coordenador | Ações de professor nas próprias disciplinas e gestão dos cursos que coordena, com consulta dos pedidos desses cursos |
| Professor | Consulta de espaços e cursos próprios, solicitação e acompanhamento das próprias reservas |
| Funcionário | Consulta de espaços, cursos e disciplinas; não solicita nem edita reservas |

O técnico administra professores, coordenadores e funcionários. O administrador também administra técnicos; o administrador principal não pode ser excluído nem transferido por essa tela.

A coordenação é atribuída **no cadastro do curso**, escolhendo um professor ou funcionário. Não se cria um coordenador diretamente pelo tipo do usuário. Ao retirar o último vínculo de coordenação, o usuário volta ao tipo anterior.

## Consultas

O primeiro menu é **Laboratórios e Salas de Aula**. A consulta organiza espaços nas linhas, tempos nas colunas e uma data selecionável no canto da grade. Há seleção de períodos com horários cadastrados ou Todos, além de laboratórios, salas ou ambos.

Os filtros destacam as ocorrências procuradas. Selecionar uma reserva destaca suas células; clicar fora da tabela remove o destaque. Há tela cheia e, para os perfis autorizados, exportação Excel.

As células usam as abreviações cadastradas do usuário, da disciplina e do curso. O curso aparece junto à disciplina, com a etapa da turma; a referência do pedido aparece junto ao usuário. Atividades avulsas usam o título informado, pois não têm disciplina vinculada.

Quando aula da turma e reserva aprovada ocupam o mesmo espaço, data e tempo, **a reserva tem prioridade na apresentação**. A célula mostra a reserva; a aula da turma permanece nos tempos sem reserva. Isso não exclui a disciplina nem altera sua grade cadastrada.

As cores dos espaços vêm do tipo cadastrado. Reservas normais usam indicação verde; avulsas, pontuais, extras e exceções usam laranja. Há destaques adicionais de pertencimento, filtros e seleção.

## Pedir reserva

- **De disciplina:** abra Cursos → Disciplinas e use Pedir reserva. Coordenadores também solicitam pelos cursos que coordenam; técnicos podem solicitar por disciplinas em geral.
- **Atividade avulsa:** abra Reservas → Pedir reserva e descreva a atividade, datas e tempos.
- **Semanal:** utiliza os dias da semana escolhidos ao longo do semestre.
- **Pontual:** utiliza datas específicas. A opção de aulas extras permite horários fora dos dias/período regulares da disciplina.

Os dias selecionados no mesmo envio pertencem a um único pedido, com decisão conjunta. O campo **Programas pedidos e observações** é único e opcional.

A reserva recebe automaticamente o semestre em exercício. Referências públicas são numeradas por semestre, com prefixos `R`, `RC` ou `RT`, conforme a origem; os números não são as chaves internas do banco.

## Analisar e alterar pedidos

Técnicos e administrador definem laboratórios por dia, aprovam ou rejeitam pedidos e alteram reservas aprovadas. A disponibilidade pode ser consultada para todos os dias em conjunto ou separadamente.

Exceções permitem definir outro laboratório, nenhum laboratório ou manter também o original em datas específicas. Uma reserva aprovada ocupa os tempos até ser efetivamente desfeita, removida ou cancelada.

Conflitos são verificados por data, laboratório e tempo, considerando alocações por dia e exceções. Determinados conflitos entre semanal e ocorrência especial podem ser resolvidos mediante exceção explícita; os demais impedem a operação. Um erro não deve gravar alteração parcial.

## Estados de um pedido

| Estado | Significado |
| --- | --- |
| Pendente | Aguarda análise; ainda não representa ocupação aprovada |
| Aprovada | Reserva efetivada, conforme seus dias e exceções |
| Rejeitada | Pedido recusado pela equipe autorizada |
| Reserva desfeita | Retirada solicitada e aceita pela equipe autorizada |
| Reserva removida | Removida diretamente pela equipe autorizada |
| Reserva cancelada | Cancelada por operação administrativa, como alteração de grade incompatível |

A **solicitação de retirada pendente** é um campo separado: o estado principal continua Aprovada e os horários continuam ocupados até o aceite. Coordenadores e professores solicitam a retirada; técnicos ou administrador aceitam.

## Cursos e disciplinas

Cada disciplina pertence a um curso e tem etapa Semestre/Ano, período, professor e dias/tempos. O curso pode oferecer mais de um período e registrar a sala de cada turma. A disciplina tem apenas um período e seus tempos regulares devem ser compatíveis com ele.

Semestre/Ano indica a etapa da turma, não o semestre em exercício. A organização das salas distingue cursos semestrais e anuais, conforme o cadastro.

Alterações de disciplina incompatíveis com reservas exigem tratamento dessas reservas. A coordenação solicita retirada à equipe autorizada, sem liberar a reserva diretamente. Alterar apenas o professor mantém o vínculo da reserva com a disciplina e atualiza seu responsável.

## Semestres

O nome é gerado com ano e semestre: por exemplo, `2026S2`. O semestre determina início, término e tempos de aula de manhã, tarde e noite. Um período pode ficar sem tempos.

Ao criar semestre a partir de outro, o sistema copia os cadastros e pedidos semanais. Avulsas, pontuais e extras não são copiadas. Exceções de laboratório não são transportadas: os dias regulares da semanal são recalculados para o intervalo novo. Confira o status de cada pedido copiado; copiar um pedido não é uma nova decisão de aprovação.

O semestre em exercício não pode ser excluído. Excluir um semestre inativo remove os dados exclusivos dele, preservando os compartilhados. A troca altera atividade e visibilidade dos cadastros; professores, coordenadores e funcionários precisam estar ativos no semestre em uso para entrar.

Administrador pode escolher outro semestre nos filtros apropriados. Técnico consulta históricos pela aba Consultar semestre. A consulta histórica de pedidos é somente de leitura.

## Importação em lote

Os formulários oferecem **Criar em lote** e download do modelo CSV. O arquivo aceita `;` ou `,`, até 500 registros e 1 MB; todas as colunas do modelo devem ser preenchidas. O sistema confere antes de criar e grava o lote inteiro em uma transação.

| Cadastro | Colunas do CSV | Complementação |
| --- | --- | --- |
| Laboratório ou sala | `Nome;Abreviação;Capacidade` | Preencher o tipo após importar |
| Disciplina | `Nome;Abreviação;Semestre/Ano;Período` | Curso herdado da tela; completar professor e dias/tempos |
| Usuário | `Nome;Login;Abreviação` | Completar tipo e senha; somente professor ou funcionário na conclusão do lote |

O semestre vigente é automático. Usuários e disciplinas incompletos ficam em vermelho e bloqueados para uso. Usuários incompletos não conseguem entrar. Espaços incompletos permanecem na lista editável, mas não aparecem nas grades de consulta nem nas grades exportadas.

Não é possível criar técnicos ou administradores em lote. Disciplinas em lote são criadas pelo administrador; técnicos e administrador importam usuários e espaços conforme suas permissões.

## Perfil e cofres

Perfil permite consultar os próprios dados e trocar senha com senha antiga, nova e confirmação. Alterações de login e abreviação exigem confirmação; o administrador principal não altera seu próprio login nem a abreviação `ADM`.

Em Administrativo → Cofres de senhas, técnicos e administrador compartilham registros com nome, programa, site, usuário, senha e observações. Nome e senha são obrigatórios. Para abrir, editar ou excluir, é exigida a senha do usuário autenticado. As ações de copiar usuário e senha ficam na visualização do cofre.
