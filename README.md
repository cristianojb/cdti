# CDTI — Controle de TI

Sistema web para gestão de laboratórios, salas de aula e reservas em um ambiente acadêmico. Reúne cursos, disciplinas, usuários, grade de aulas e histórico de reservas organizado por semestre.

O servidor pode ser executado em um computador da instituição e acessado pelo navegador de outras máquinas na rede local. Não depende do Codex para funcionar quando instalado com Python e as dependências do projeto.

**Versão atual: 1.1.0.** [Baixar instalador Windows x64](https://github.com/cristianojb/cdti/releases/download/v1.1.0/CDTI-Instalador-1.1.0-windows-x64.exe) · [Alterações da versão](CHANGELOG.md).

## Funcionalidades

- Consulta diária de ocupação, com espaços nas linhas e tempos de aula nas colunas.
- Seleção de períodos, filtros, tela cheia e destaque das reservas na grade.
- Pedidos semanais, pontuais e de atividades avulsas; opção de aulas extras em pedidos pontuais.
- Um pedido pode reunir vários dias, com laboratório separado por dia e exceções para datas específicas.
- Aprovação, rejeição, alteração, solicitação de retirada e remoção de reservas, conforme o perfil.
- Cadastro de cursos, disciplinas, usuários, salas, laboratórios e tipos com cores de identificação.
- Importação por CSV, com conferência antes de gravar e identificação de cadastros incompletos.
- Coordenação definida pelo curso e gestão de semestres com grade de horários própria.
- Exportação Excel com abas Geral, Semanal e por laboratório.
- Cofres de senhas compartilhados entre técnicos e administrador, com reautenticação.
- Backup e restauração completos pela interface administrativa.

## Tecnologias

| Camada | Implementação |
| --- | --- |
| Interface | HTML, CSS e JavaScript, sem framework de frontend |
| Servidor | Python, `http.server.ThreadingHTTPServer` e API JSON |
| Persistência | SQLite, acessado com `sqlite3` |
| Autenticação | Senhas com salt e scrypt; sessões independentes por aba, autorizadas por cabeçalhos |
| Cofres | Criptografia Fernet, da biblioteca `cryptography` |
| Exportação | `XlsxWriter` e modelo de controles em `excel_assets/` |
| Inicialização no Windows | PowerShell e Agendador de Tarefas |

## Começar

Para instalar no Windows sem Python, baixe o executável na página de [Releases](https://github.com/cristianojb/cdti/releases) e siga o [guia do instalador](docs/INSTALADOR-WINDOWS.md). Os comandos abaixo são para executar a partir do código-fonte.

Use **Python 3.12** para reproduzir o ambiente em que esta versão foi verificada. No PowerShell, dentro da pasta do projeto:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe app.py
```

Acesse [http://localhost:8080](http://localhost:8080). Na primeira abertura de uma base vazia, defina a senha do administrador e a grade de horários. O instalador cria apenas o administrador com login `admin`, sem contas ou cadastros de demonstração; veja o [primeiro acesso](docs/INSTALACAO.md#primeiro-acesso).

O arquivo `cdti.db` é criado localmente. **Não envie a base utilizada pela instituição para o GitHub.** A estrutura é criada e atualizada ao iniciar, sem exigir um banco preenchido no repositório.

## Documentação

| Documento | Conteúdo |
| --- | --- |
| [Instalação e operação](docs/INSTALACAO.md) | Dependências, execução, rede local, início automático e diagnóstico |
| [Instalador Windows](docs/INSTALADOR-WINDOWS.md) | Instalação pelo executável, atualização, dados e compilação |
| [Guia de uso e regras](docs/GUIA-DE-USO.md) | Perfis, consultas, reservas, semestres e importações |
| [Arquitetura](docs/ARQUITETURA.md) | Fluxo da aplicação, módulos, dados e principais rotas |
| [Backup e segurança](docs/BACKUP-E-SEGURANCA.md) | Exportação, restauração, cofres e dados locais |
| [Autenticação por aba](docs/AUTENTICACAO-POR-ABA.md) | Login separado, recarga, duplicação e limites dos navegadores |
| [Desenvolvimento](docs/DESENVOLVIMENTO.md) | Testes isolados, manutenção e preparação para o GitHub |

## Organização do projeto

```text
app.py                      Servidor HTTP, autenticação e reservas
index.html / style.css      Estrutura e apresentação
app.js / admin.js           Navegação e administração
teacher.js                  Solicitação e acompanhamento de reservas
lab_schedule.js             Grades de consulta de espaços
academic_csv.* / lab_csv.py  Importação em lote
semester_*.py               Semestres, atividade, horários e cópia
reservation_locations.py    Alocações e exceções por data
classroom_schedule.py       Aulas da turma nas salas dos cursos
password_vault.py / vault.js Cofres de senhas
backup_ops.py               Backup e restauração
excel_*.py / excel_assets/   Geração de planilhas
test_*.py / test_*.cjs       Verificações de backend e interface
docs/                       Documentação
```

## Escopo atual

Esta versão usa um servidor HTTP simples e foi construída para operação local e em rede interna. Não oferece HTTPS nativo, recuperação de senha por e-mail nem notificações externas. Sessões são encerradas quando o processo do servidor é reiniciado. Reservas semanais seguem os dias da semana dentro do semestre, sem exclusão automática de feriados.

Não há licença de distribuição definida neste repositório. Antes de publicar ou autorizar reutilização, o responsável pelo projeto deve escolher uma licença e conferir os arquivos incluídos.
