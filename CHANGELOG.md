# Histórico de alterações

## 1.1.0 — 21/12/2026

### Login independente por aba

- Abrir nova aba exige login próprio, mesmo quando outra já está conectada.
- Abas da mesma conta Windows e do mesmo perfil do navegador podem usar usuários diferentes.
- Atualizar uma aba autenticada preserva seu login e sua navegação.
- Sair ou fechar uma aba não desconecta as demais, inclusive quando usam o mesmo usuário.
- Não há prazo de inatividade; tabela aberta, troca de foco e troca de janela não encerram a sessão.
- Navegações novas e restaurações reconhecidas não retomam automaticamente a identidade anterior.

### Autorização das APIs

- Credencial aleatória e identificador da aba passam a ser exigidos nos cabeçalhos das APIs protegidas.
- O cookie de sessão antigo deixa de autenticar usuários, inclusive quando restaurado pelo navegador.
- Downloads de backup e Excel usam a autenticação da própria aba.
- Troca de senha, exclusão de usuário e restauração de backup mantêm as invalidações de sessão necessárias.
- Credenciais não são guardadas em `localStorage`, URLs ou mensagens entre abas.

### Duplicação e restauração

A retomada é restrita a navegações reportadas como recarga. Web Locks e, quando necessário, BroadcastChannel verificam a posse da identidade da aba. Os cenários comuns foram verificados em Chrome e Edge, incluindo cópia do armazenamento, HTTP de rede local e fechamento/reabertura com restauração de sessão.

**Não há garantia universal de detecção:** navegadores podem reportar restauração como recarga; em HTTP sem Web Locks, uma aba congelada ou comunicação suspensa pode escapar da consulta por BroadcastChannel. Veja os [limites detalhados](docs/AUTENTICACAO-POR-ABA.md#limites-conhecidos).

### Atualização e dados

Instale a nova versão na mesma pasta do programa. Depois, pressione F5 e entre novamente em cada aba. A alteração não redefine senhas nem remove usuários, disciplinas, cursos, espaços, reservas ou cofres. O banco e a chave dos cofres continuam em `C:\ProgramData\CDTI` nas instalações pelo executável.

O instalador inclui o novo módulo de autenticação e a documentação atualizada. Não exige Python instalado. Scripts de verificação foram atualizados para o novo protocolo; os testes usam bases isoladas.

## 1.0.0 — 03/12/2026

- Primeiro instalador Windows 10/11 de 64 bits, com Python e bibliotecas incluídos.
- Início automático antes do login por tarefa do Windows, executada como LOCAL SERVICE.
- Programa separado do banco, chave, logs e backups em ProgramData.
- Instalação limpa com apenas o administrador `admin` e senha definida pelo responsável.
- Atualização e desinstalação preservam os dados da instalação.
- Código, documentação e instalador publicados no GitHub.
