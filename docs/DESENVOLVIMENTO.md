# Desenvolvimento e publicação do código

[Voltar ao README](../README.md)

## Ambiente separado

Instale as dependências em `.venv`, conforme o [guia de instalação](INSTALACAO.md). Para desenvolvimento, selecione outra base antes de executar ou importar `app.py`:

```powershell
$env:CDTI_DB = Join-Path $PWD 'cdti-desenvolvimento.db'
$env:PORT = '8081'
.\.venv\Scripts\python.exe app.py
```

Não utilize o banco operacional para testes. O módulo `app.py` instancia `Store` ao ser importado e executa criação/migração da base. Também não execute scripts antigos de limpeza, carga ou comparação sem verificar o banco que eles abrem.

## Verificação

Os dados fictícios de testes ficam em `test_support.py`, sem participação na instalação HTTP. Os testes de backend usam `unittest`; vários criam bancos temporários e usam `test_backup` como inicialização isolada. Ainda assim, defina explicitamente uma base descartável ao executar testes que importam a aplicação:

```powershell
$env:CDTI_DB = Join-Path ([IO.Path]::GetTempPath()) ('cdti-testes-' + [guid]::NewGuid().ToString('N') + '.db')
.\.venv\Scripts\python.exe -m unittest test_backup test_academic_csv test_lab_csv test_schedule_abbreviations
```

Exemplos de verificações JavaScript que usam apenas Node.js e seus módulos nativos:

```powershell
node test_classroom_priority.cjs
node test_schedule_abbreviations.cjs
node --check app.js
node --check admin.js
node --check lab_schedule.js
```

Os testes de navegador, como `test_schedule_abbreviations_ui.py`, usam Playwright e Chrome. Os executores atuais procuram Node.js e Playwright no runtime local de desenvolvimento original; adapte esses caminhos para uma instalação diferente. Eles não estão incluídos nas dependências Python de execução.

Não há promessa de execução portátil de toda a coleção histórica de testes. Alguns dependem de seletores antigos, dados locais ou fixtures de investigação não publicadas. Por exemplo, existem testes antigos de períodos que ainda procuram uma aba com identificador anterior. Para uma alteração, selecione verificações coerentes com o fluxo atual e confira o resultado antes de afirmar que passou.

## Convenções de manutenção

- Valide permissões, dados e vínculos no servidor, mesmo quando a interface já os limita.
- Preserve transações integrais em lotes, alterações e decisões de reservas.
- Resolva datas, tempos e laboratórios pelas funções de domínio; não ignore exceções.
- Preserve os IDs internos e a separação das referências públicas por semestre.
- Ao criar campos persistidos, revise migração, backup/restauração e cópia de semestre.
- Use as abreviações cadastradas na grade; nomes completos podem permanecer em detalhes e dicas.
- Não reinicie o serviço para mudanças exclusivamente estáticas. Reinicie o processo para mudanças Python e confira a versão carregada.

## Preparar para o GitHub

A documentação descreve o código; ela não publica a instalação nem hospeda o sistema. GitHub Pages não executa o servidor Python ou o SQLite desta aplicação.

1. Escolha um nome para o repositório e sua visibilidade.
2. Revise o `.gitignore` e os arquivos que serão incluídos.
3. Não envie base, chave, backups, logs, anexos, importações reais ou capturas com dados pessoais.
4. Inclua o código, `requirements.txt`, documentação e `excel_assets/navigation-controls.xlsx`.
5. Revise eventuais caminhos locais e dados pessoais também dentro de scripts e testes históricos.
6. Escolha uma licença de distribuição conforme a titularidade do projeto; nenhuma foi atribuída automaticamente.

Se ainda não houver um repositório Git, os comandos abaixo inicializam apenas a cópia local. Eles são instruções para o responsável, não foram executados para publicar este projeto:

```powershell
git init
git status --short --untracked-files=all
git add .
git diff --cached --stat
git diff --cached
```

Revise o que foi preparado antes de fazer o commit. Se algo confidencial já estiver rastreado, o `.gitignore` não o remove: retire-o do índice e, se já foi enviado, trate também o histórico e a substituição de credenciais expostas. Depois da revisão, faça o commit e conecte o remoto do repositório escolhido.

## Documentação histórica

`docs/superpowers/plans/` reúne planos de implementação anteriores. Eles ajudam a entender decisões, mas não substituem os guias atuais. Relatórios de importação e evidências de uma instalação real devem permanecer locais, sem acompanhar a publicação pública.
