# Backup e segurança

[Voltar ao README](../README.md)

## Gerar backup

Entre como administrador, abra Backup e gere o arquivo completo. Guarde o download fora da máquina do servidor e controle quem pode acessá-lo.

O arquivo `.cdti-backup` contém uma cópia SQLite com os dados da instalação: usuários, hashes de senha, cursos, disciplinas, espaços, tipos, semestres, perfis, pedidos, datas, alocações, exceções, observações e cofres. Ele é separado de relatórios TXT e planilhas Excel; esses relatórios não substituem um backup.

Se houver cofres cadastrados, a exportação também inclui o material necessário para recuperar a chave que os abre. **O backup completo não é um arquivo integralmente criptografado e permite recuperar os segredos dos cofres.** Trate-o como informação confidencial, mesmo que as colunas dos cofres estejam criptografadas.

## Restaurar

1. Entre como administrador e abra Backup.
2. Selecione um arquivo completo gerado pelo sistema.
3. Leia a confirmação de substituição dos dados atuais.
4. Escolha se deseja gerar antes uma cópia da base atual.
5. Confirme e aguarde o término.
6. Entre novamente e confira semestre, espaços e reservas na consulta.

A restauração **substitui todos os dados atuais**, não faz mesclagem. O servidor valida formato, limite de tamanho, integridade SQLite, tabelas, compatibilidade e regras antes de substituir a base. O limite atual do arquivo é 20 MB. Migrações de versões anteriores previstas no código são aplicadas à cópia a restaurar.

Quando solicitada, a cópia de segurança anterior fica em `backups/antes-restauracao-*.cdti-backup`. A restauração encerra as sessões existentes.

## Banco e chave dos cofres

Na instalação padrão:

```text
cdti.db            Base de dados
cdti.db.vault-key  Chave dos cofres
```

Ao mudar `CDTI_DB`, o nome da chave acompanha o caminho da base com o sufixo `.vault-key`. Ela é criada quando necessária para gravar um cofre. Copiar apenas o SQLite de uma instalação com cofres não garante recuperação das senhas; prefira o backup completo da interface.

Não copie uma base SQLite em uso com uma operação simples de arquivo como se fosse um backup consistente. A exportação utiliza a API de backup do SQLite. Uma cópia manual com o serviço parado também precisa preservar a chave correspondente.

## Autenticação e permissões

- As senhas de login são armazenadas como hashes scrypt com salt individual.
- Cada aba utiliza token aleatório próprio e identificador exigidos nos cabeçalhos da API. O cookie antigo não autentica mais o usuário.
- A retomada em recarga utiliza `sessionStorage`; não há credencial de login em `localStorage`. [Veja comportamento e limites de duplicação/restauração](AUTENTICACAO-POR-ABA.md).
- Nova aba pede autenticação e logout afeta somente a sessão atual. Não há timeout por inatividade.
- Sessões ficam em memória e são perdidas ao reiniciar o servidor.
- Senha temporária definida pela equipe exige troca no próximo acesso.
- Usuários de lote com dados obrigatórios pendentes não podem entrar.
- Autorização de operações também é validada no servidor.
- Senhas e observações dos cofres usam Fernet; abrir, editar e excluir exige reautenticação.
- O desbloqueio dos cofres tem controle de tentativas incorretas. Isso não equivale a proteção geral de login contra tentativas repetidas.

## Arquivos fora do GitHub

O `.gitignore` cobre bases, chaves, backups, logs, anexos recebidos, relatórios locais, arquivos de importação e ambientes de execução. Ele não apaga arquivos nem remove automaticamente algo que já tenha sido versionado.

Antes de publicar, confira também os arquivos já rastreados e as capturas de tela: nomes, logins, reservas e conteúdo de cofres podem aparecer fora do banco. Use exemplos fictícios na documentação e não envie a pasta do projeto inteira por upload sem essa seleção.

O modelo `excel_assets/navigation-controls.xlsx` é um recurso do código e deve acompanhar a publicação; não é uma planilha com as reservas reais da instituição.

## Limitações para publicação na internet

O servidor fornecido usa HTTP simples e a biblioteca padrão do Python. As credenciais da API precisam de proteção de transporte em redes não confiáveis. O token da aba é acessível ao JavaScript da própria origem, o que exige prevenção de XSS; ele não tem a proteção `HttpOnly` de um cookie. Não há expiração temporal geral de sessão nem limitação geral de tentativas de login. A verificação de origem das requisições considera HTTP.

Portanto, colocar um proxy HTTPS à frente, sozinho, não torna essa versão pronta para exposição pública. Uma implantação desse tipo exige revisão de autenticação, sessões, verificação de origem/proxy, certificados, operação e proteção dos dados. O uso previsto por esta documentação é em máquina local ou rede interna controlada.
