# Arquitetura

[Voltar ao README](../README.md)

## Fluxo da aplicação

```mermaid
flowchart LR
    A[Navegador: HTML, CSS e JavaScript] -->|HTTP e JSON| B[Handler em app.py]
    B --> C[Autenticação e permissões]
    C --> D[Store e módulos de domínio]
    D --> E[(SQLite)]
    D --> F[Exportação Excel]
    D --> G[Backup completo]
    D --> H[Criptografia dos cofres]
    H --> I[Chave local da instalação]
```

`index.html` carrega os scripts diretamente, sem etapa de compilação. `app.js` controla autenticação, navegação, estado e chamadas à API. Os demais scripts cuidam dos formulários, cadastros, consultas e cofres.

O `Handler` recebe requisições, identifica a sessão e encaminha a operação. `Store` oferece acesso à base e operações centrais; módulos específicos concentram regras administrativas, semestres, importações, alocações, backup e exportação. Permissões são conferidas no servidor, além dos controles da interface.

As operações de escrita usam transações e mecanismos de sincronização do processo. Na aprovação, o servidor calcula as alocações efetivas por data, considera exceções, verifica colisões e só então grava a decisão.

## Módulos

| Arquivos | Responsabilidade |
| --- | --- |
| `app.py` | Entrada HTTP, sessões, `Store`, solicitações, aprovação e retirada |
| `tab_sessions.py`, `tab_auth.js` | Credenciais por aba, validação de cabeçalhos e retomada controlada em recarga |
| `admin_ops.py`, `subject_creation.py` | Cadastros, permissões, referências e criação de disciplina |
| `coordinator_roles.py` | Coordenação derivada dos cursos e tipo anterior do usuário |
| `subject_reservation_ops.py`, `pending_request_ops.py` | Edição e consequências sobre pedidos/reservas |
| `reservation_locations.py` | Laboratório base, exceções e múltiplos laboratórios efetivos |
| `semester_ops.py`, `semester_clone.py` | Gestão, ativação, cópia e exclusão de semestre |
| `semester_membership.py`, `semester_activity.py` | Vínculos e atividade no semestre |
| `semester_timetable.py`, `slot_periods.py` | Grade de horários e compatibilidade dos períodos |
| `semester_identifiers.py` | Numeração pública por entidade e semestre |
| `course_rooms.py`, `space_registry.py` | Salas por turma e identificação dos espaços |
| `classroom_schedule.py` | Aula prevista por turma, sala, dia e tempo |
| `lab_types.py`, `lab_order.py` | Tipos, cores e ordem dos espaços |
| `lab_csv.py`, `academic_csv.py`, `batch_completion.py` | Importação atômica e pendências de preenchimento |
| `password_vault.py`, `backup_ops.py` | Cofres, chave de recuperação, backup e restauração |
| `excel_export.py`, `excel_workbook.py`, `excel_controls.py` | Dados, planilha e controles de navegação do Excel |

## Persistência

O banco padrão é `cdti.db`. O caminho pode ser definido por `CDTI_DB`. A inicialização executa criação de tabelas e migrações incrementais; não há uma ferramenta externa de migração nem ORM.

| Tabela | Dados principais |
| --- | --- |
| `users` | Identidade, login, tipo efetivo/anterior, hash, abreviação, atividade e pendências |
| `courses` | Curso, sigla, coordenação por ID, períodos, salas por turma e semestre |
| `subjects` | Disciplina, abreviação, curso, professor, etapa, período, horários e situação |
| `labs` | Laboratórios e salas, abreviação, capacidade, tipo, ordem e semestre |
| `lab_types` | Tipos compartilhados, cores e indicação de sala de aula |
| `requests` | Pedidos, responsáveis, solicitantes, status, alocações, datas, exceções e observações |
| `semesters` | Ano, número, nome, datas e grade do semestre |
| `semester_selection` | Semestre em exercício |
| `semester_user_profiles` | Perfis históricos dos usuários por semestre |
| `record_identifiers` | Referências públicas permanentes por entidade e semestre |
| `settings`, `official_slots` | Configuração e tempos oficiais em uso |
| `password_vault` | Dados dos cofres e conteúdo criptografado |

As relações descritas são de domínio; parte da integridade é validada pelo código e por triggers, não apenas por chaves estrangeiras SQL.

Horários e alocações utilizam JSON em campos como `subjects.schedules`, `requests.dates`, `requests.schedule_details` e `requests.lab_exceptions`. `request_labs_on_date()` resolve os laboratórios efetivos de um pedido, incluindo a opção de manter o laboratório original.

Os IDs internos sustentam referências entre registros. As referências exibidas ao usuário são separadas, numeradas por semestre. Usuários técnicos e administrador têm identificadores públicos com prefixo `T`. O histórico acadêmico dos usuários envolve perfis por semestre; não deve ser tratado como cópia independente de todas as credenciais a cada semestre.

## Consultas: aulas e reservas

A consulta de reservas vem de `Store.lab_schedule()`. As aulas da turma vêm de `classroom_schedule()`, usando as salas atribuídas ao curso e os horários das disciplinas. `mergeClassroomReservations()` e `combinedConsultData()`, em `lab_schedule.js`, compõem a grade exibida.

Nessa composição, a reserva aprovada substitui visualmente a aula da turma apenas nos tempos sobrepostos. Essa prioridade é de apresentação: não elimina a disciplina e não autoriza sobrepor duas reservas aprovadas.

Abreviações são dados de cadastro. A consulta usa os campos do usuário, da disciplina e do curso, inclusive o perfil histórico quando necessário. Não deve recalcular o nome do professor na célula a partir do primeiro e último nome.

## API principal

Todas as rotas abaixo são relativas ao servidor da aplicação. Requisições de escrita recebem JSON. Fora de instalação/login e status, o acesso depende da sessão e do perfil. Esta tabela é um mapa de manutenção, não uma especificação completa dos corpos JSON.

| Método | Rotas | Finalidade |
| --- | --- | --- |
| GET | `/api/status` | Estado da instalação e capacidades da versão |
| POST | `/api/setup`, `/api/login`, `/api/logout` | Instalação e autenticação |
| GET | `/api/state` | Estado visível ao usuário e semestre selecionado permitido |
| GET | `/api/lab-schedule`, `/api/classroom-schedule` | Grades por data e semestre permitido |
| POST | `/api/requests`, `/api/requests-batch` | Pedidos avulsos e conjuntos de dias |
| POST | `/api/edit-request` | Edição de pedido pendente |
| POST | `/api/approve`, `/api/reject` | Decisão sobre pedido |
| POST | `/api/change-reservation-labs` | Alteração de reserva aprovada |
| POST | `/api/request-cancellation`, `/api/accept-cancellation`, `/api/remove-reservation` | Retirada e remoção |
| POST | `/api/admin` | Consulta e gestão de cadastros, conforme ação e entidade |
| POST | `/api/labs-csv`, `/api/academic-csv` | Conferência e criação de lote |
| POST | `/api/semesters`, `/api/activate-semester`, `/api/edit-semester`, `/api/delete-semester` | Gestão de semestres |
| POST | `/api/change-password`, `/api/change-profile` | Perfil e senha |
| POST | `/api/password-vault` | Operações dos cofres |
| GET | `/api/backup`, `/api/export-lab-schedule` | Download de backup e Excel |
| POST | `/api/restore` | Restauração completa, confirmada pelo administrador |

## Limites da implementação

Há um processo de aplicação com sessões em memória. Executar múltiplos processos sobre a mesma instalação não cria sessões compartilhadas. O frontend usa requisições HTTP e atualização de estado; não há WebSocket, fila de mensagens ou serviço de e-mail. Scripts de manutenção antigos e relatórios locais não fazem parte do fluxo normal da API.
