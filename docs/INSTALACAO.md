# Instalação e operação

[Voltar ao README](../README.md)

## Requisitos

- Python 3.12, com `pip` e `venv`.
- Navegador atualizado e permissão de escrita na pasta da base e da chave dos cofres.
- Windows e PowerShell para os scripts de inicialização automática.

Node.js não é necessário para executar o sistema. Alguns testes de interface usam Node.js, Playwright e Chrome.

## Instalar em uma nova máquina

Baixe ou clone o código e abra um terminal na raiz do projeto. No PowerShell:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe app.py
```

Os comandos chamam diretamente o Python do ambiente virtual, sem exigir ativação. Mantenha `excel_assets/` junto ao código: ela contém o modelo dos controles usados no Excel.

Para execução manual em Linux/macOS:

```sh
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python app.py
```

Os scripts PowerShell são específicos do Windows. Não há configuração de serviço Linux fornecida nesta versão.

## Primeiro acesso

Abra [http://localhost:8080](http://localhost:8080). Em uma base vazia, preencha a senha inicial do administrador e os tempos de aula por período.

O instalador atual cria um ambiente demonstrativo, com cursos, disciplinas e laboratórios fictícios, além destas contas:

| Login | Senha inicial |
| --- | --- |
| `admin` | Definida na instalação |
| `professor` | `prof123` |
| `tecnico` | `tec123` |
| `coordenador` | `coord123` |

Essas credenciais são exemplos públicos do instalador, não credenciais de uma instalação já utilizada. Antes de usar dados reais, altere as senhas e ajuste ou remova os exemplos pela administração. Não execute scripts históricos de limpeza/importação sem revisar suas operações.

## Configuração por ambiente

| Variável | Padrão | Finalidade |
| --- | --- | --- |
| `PORT` | `8080` | Porta HTTP de `app.py` |
| `CDTI_DB` | `cdti.db`, junto de `app.py` | Caminho da base SQLite |
| `PYTHONUTF8` | Configuração do Python | Pode ser `1` para saída UTF-8 |

Exemplo de ambiente separado:

```powershell
$env:PORT = '8081'
$env:CDTI_DB = Join-Path $PWD 'cdti-desenvolvimento.db'
$env:PYTHONUTF8 = '1'
.\.venv\Scripts\python.exe app.py
```

Escolha a base antes de iniciar: importar `app.py` também instancia o armazenamento e pode criar ou atualizar o banco selecionado.

## Acesso pela rede local

O servidor escuta em `0.0.0.0`. Em outra máquina da mesma rede, utilize `http://NOME-DO-SERVIDOR:8080` ou `http://IP-DO-SERVIDOR:8080`.

`localhost` aponta sempre para a máquina em que o navegador está aberto. O nome do servidor depende da resolução de nomes da rede. No servidor, `hostname` informa o nome e `ipconfig` mostra os endereços.

O firewall deve permitir a conexão. O script de configuração automática cria uma regra TCP 8080 limitada à sub-rede local. Não publique essa porta diretamente na internet; consulte [Backup e segurança](BACKUP-E-SEGURANCA.md).

## Iniciar antes do login no Windows

Abra o PowerShell **como administrador**, entre na pasta do projeto e execute:

```powershell
$cdtiPython = (Resolve-Path '.\.venv\Scripts\python.exe').Path
.\configurar-inicio-cdti.ps1 -Python $cdtiPython
```

O script registra a tarefa `CDTI - Iniciar com o Windows`, com gatilho na inicialização, execução S4U e supervisor em segundo plano. O sistema não depende de uma sessão interativa. O diretório e o interpretador precisam continuar acessíveis à conta configurada; o parâmetro `-Conta 'DOMINIO\usuario'` permite indicar outra conta.

Os inicializadores fixam **porta 8080 e banco `cdti.db` na pasta do projeto**, independentemente das variáveis usadas na execução manual. Seus padrões de procura de Python incluem o ambiente local de desenvolvimento original; em uma nova instalação, informe explicitamente o Python da `.venv`.

Para iniciar em segundo plano manualmente:

```powershell
.\iniciar-automatico.ps1 -PythonExecutable (Resolve-Path '.\.venv\Scripts\python.exe').Path
```

## Atualizar o código

1. Gere um backup completo pela interface administrativa.
2. Atualize o código preservando a base e a chave dos cofres.
3. Instale as dependências indicadas no `requirements.txt` da versão recebida.
4. Alterações em HTML/CSS/JavaScript exigem recarregar o navegador. Alterações em Python exigem reiniciar o processo do servidor.
5. Após reiniciar, entre novamente: as sessões ficam na memória do processo.

Na instalação automática, use o Agendador de Tarefas e confira o processo Python que escuta na porta. Encerrar apenas a tarefa pode deixar um processo filho em execução; identifique o processo correto antes de interrompê-lo. Não é necessário reiniciar o computador.

## Diagnóstico

| Situação | Verificação |
| --- | --- |
| O sistema não abre | Consulte `http://localhost:8080/api/status` no servidor e confirme o processo na porta |
| Local funciona, rede não | Confira endereço, rede, firewall e resolução do nome |
| Erro de dependência | Instale os pacotes com o mesmo Python usado pelo serviço |
| Porta ocupada | Evite duas instâncias; confira `Get-NetTCPConnection -LocalPort 8080 -State Listen` |
| Cofre não abre | Confira a chave correspondente à base ou restaure um backup completo |
| Login recusado após trocar semestre | Confira atividade, vínculo com o semestre e pendências do cadastro |

Os scripts geram `startup.log`, `server.log`, `server-error.log` e `configurar-inicio-cdti.log`. Não publique logs de uma instalação real.
