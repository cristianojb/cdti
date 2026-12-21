# Instalador Windows

[Voltar ao README](../README.md)

## Instalação para uso

Baixe `CDTI-Instalador-1.1.0-windows-x64.exe` na página de [Releases](https://github.com/cristianojb/cdti/releases). O instalador inclui Python, bibliotecas, interface e o modelo Excel; não é necessário instalar Python, Git ou Codex na máquina de destino.

Requisitos: Windows 10/11 de 64 bits, navegador e uma conta com permissão de administrador para instalar. O executável desta versão não tem certificado de assinatura digital; o Windows pode solicitar confirmação de sua procedência. O arquivo `SHA256SUMS` da Release permite conferir o download:

```powershell
Get-FileHash .\CDTI-Instalador-1.1.0-windows-x64.exe -Algorithm SHA256
```

1. Execute o instalador e aceite a solicitação do Windows.
2. Escolha o diretório do programa e conclua a instalação.
3. Abra o atalho **CDTI** e acesse `http://localhost:8080`.
4. Em uma instalação sem dados, configure a senha do `admin`, o semestre e os horários. Não são criados cadastros de demonstração.

O instalador registra a tarefa **CDTI Server**, executada como **LOCAL SERVICE** na inicialização do Windows. Assim, o servidor pode funcionar antes do login e continuar depois de sair da conta do Windows. Também cria uma regra de firewall para a porta 8080, limitada à sub-rede local.

Em outro computador da mesma rede, utilize `http://NOME-DO-SERVIDOR:8080` ou o IP. O nome depende da resolução de nomes da rede.

## Atualização para a versão 1.1.0

Esta versão introduz [login independente por aba](AUTENTICACAO-POR-ABA.md). Cada aba exige autenticação própria; atualizar a página mantém seu login, e sair de uma aba não desconecta as demais. Não foi acrescentado limite de inatividade.

Depois de instalar sobre a versão anterior, atualize as páginas abertas com F5 e entre novamente em cada aba. O cookie de sessão antigo não é aceito pelas APIs. Banco, cadastros, reservas e senhas são preservados.

Os cenários comuns de cópia e restauração foram verificados em Chrome e Edge. A detecção depende dos sinais fornecidos pelo navegador; situações especiais podem ser indistinguíveis de recarga. Consulte os [limites conhecidos](AUTENTICACAO-POR-ABA.md#limites-conhecidos) e o [histórico de alterações](../CHANGELOG.md).

## Programa e dados separados

| Conteúdo | Local padrão |
| --- | --- |
| Programa | `C:\Program Files\CDTI` |
| Banco | `C:\ProgramData\CDTI\cdti.db` |
| Chave dos cofres | `C:\ProgramData\CDTI\cdti.db.vault-key` |
| Logs | `C:\ProgramData\CDTI\server.log` e `server-error.log` |
| Backups anteriores à restauração | `C:\ProgramData\CDTI\backups` |

O diretório de dados é acessível ao serviço e aos administradores do Windows. Não o coloque em pastas temporárias nem o publique no GitHub.

## Atualizar e desinstalar

Gere um backup pela interface antes de atualizar. Execute a nova versão do instalador sobre a mesma pasta. A tarefa e o executável dessa instalação são interrompidos para substituir os arquivos; banco, chave, logs e backups ficam separados e são mantidos.

A desinstalação remove os arquivos do aplicativo, atalhos, tarefa e regra de firewall. **Ela mantém `ProgramData\CDTI` e todos os dados.** A remoção definitiva desses dados é uma operação manual do responsável.

Se já existir outro servidor na porta 8080, o instalador pede que a instalação anterior seja encerrada. Ele não encerra outros programas nem migra automaticamente o banco de uma instalação antiga em código-fonte. Para migrar, faça um backup completo no sistema antigo e restaure pelo novo, após encerrar o servidor anterior. Desative também a inicialização automática antiga para evitar disputa pela porta no próximo reinício. Uma cópia somente do banco pode perder acesso aos cofres.

## Diagnóstico

Consulte `http://localhost:8080/api/status`, os logs em ProgramData e a tarefa **CDTI Server** no Agendador de Tarefas. Para iniciar a tarefa manualmente, abra PowerShell como administrador:

```powershell
Start-ScheduledTask -TaskName 'CDTI Server'
```

O atalho só abre o navegador; não inicia uma segunda cópia do servidor. Para ambientes de teste isolados, o executável aceita `--serve --data-dir CAMINHO --port PORTA`. Não use esse comando para abrir outra cópia da base que está em uso.

## Compilar a partir do código

Use Windows x64, Python 3.12, as dependências em `requirements-build.txt` e Inno Setup 6.7.3 ou compatível. O compilador pode ser utilizado em modo portátil. A aplicação é empacotada com PyInstaller em formato de diretório e o instalador reúne esse diretório em um único download.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-build.txt
.\packaging\windows\build.ps1 -Python .\.venv\Scripts\python.exe -Iscc 'C:\Ferramentas\InnoSetup\ISCC.exe'
```

Os resultados ficam em `dist\release`. `dist` e `build` não são versionados. O modo `-IsolatedTest` gera um instalador de verificação, sem tarefa, firewall ou atalhos, com identidade de desinstalação separada; esse instalador de teste não deve ser publicado como versão de uso.

O pacote só inclui os recursos explicitamente declarados em `packaging/windows/cdti.spec`. Bancos, chaves, backups, anexos, ferramentas de compilação e dados dos testes não entram no executável distribuído.

Referências das ferramentas: [PyInstaller](https://pyinstaller.org/en/stable/operating-mode.html) e [Inno Setup](https://jrsoftware.org/inno-setup).
