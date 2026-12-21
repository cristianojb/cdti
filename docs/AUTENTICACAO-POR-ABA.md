# Autenticação independente por aba

[Voltar ao README](../README.md)

## Comportamento

- Abrir outra aba exige login próprio, mesmo que já exista uma aba conectada.
- Duas abas podem usar usuários diferentes na mesma conta do Windows e no mesmo perfil do navegador.
- Atualizar a aba autenticada preserva seu login e sua navegação.
- Sair ou fechar uma aba não desconecta as demais, inclusive quando usam o mesmo usuário.
- Não há limite de inatividade. Deixar a tabela aberta, mudar de janela ou trocar o foco não encerra a sessão.
- Navegações novas e restaurações reconhecidas não retomam automaticamente a identidade anterior.

Na primeira atualização para essa versão, entre novamente em cada aba: as sessões antigas por cookie deixam de autenticar o sistema.

## Como a API é autorizada

O login gera uma credencial aleatória exclusiva da sessão. Toda API protegida exige os dois cabeçalhos:

```http
Authorization: Bearer CREDENCIAL_DA_SESSAO
X-CDTI-Tab: IDENTIFICADOR_DA_ABA
```

`POST /api/login` também exige `X-CDTI-Tab` e devolve `session_token` junto aos dados do usuário. O cliente guarda essa credencial somente na memória e em `sessionStorage`, para permitir recarga; nunca em `localStorage`, URLs ou mensagens entre abas. Downloads de backup e Excel usam os mesmos cabeçalhos.

O servidor ignora o cookie antigo `session`, inclusive se o navegador o restaurar. Um pedido sem os cabeçalhos corretos não recebe os dados da conta. Logout revoga só a credencial atual; alterações de senha, exclusões de usuário e restauração de backup continuam invalidando as sessões necessárias por segurança.

As sessões do servidor ficam em memória. Fechar uma aba não depende de `unload`/`beforeunload` para fazer logout; a próxima navegação exige login pelo mecanismo de retomada do cliente. Uma credencial não explicitamente revogada pode permanecer na memória do servidor até sua invalidação ou o reinício do processo. Não há prazo de expiração por inatividade.

## Duplicação, recarga e restauração

O navegador pode copiar `sessionStorage` ao abrir uma aba a partir de outra e pode restaurá-lo depois de fechar. Por isso, apenas a existência de um token nesse armazenamento não basta para retomá-lo.

O cliente retoma a credencial somente quando a navegação é reportada como **reload**. Navegação comum e retorno por histórico descartam o snapshot. Em contextos compatíveis, Web Locks exige posse exclusiva da identidade da aba. Em HTTP da rede local, onde essa API pode não estar disponível, BroadcastChannel consulta outras abas sem transmitir credenciais. Retorno de documento por bfcache também exige novo login.

## Limites conhecidos

Não há uma identificação universal, fornecida por todos os navegadores, que distinga recarga legítima, duplicação e restauração em todas as situações.

- Em HTTP sem Web Locks, a consulta por BroadcastChannel espera resposta por 400 ms. Uma aba congelada, um navegador que suspenda a comunicação, ou dois snapshots iguais iniciados simultaneamente podem escapar dessa detecção se a navegação também for reportada como recarga.
- Se o navegador reportar uma restauração como `reload` e não houver outro proprietário detectável, ela pode ser indistinguível de uma atualização normal da página.
- Se `sessionStorage` estiver bloqueado, o login funciona na memória da aba, mas poderá ser solicitado novamente ao atualizar.

Esses limites não representam um prazo de inatividade implementado pelo sistema. Na verificação automatizada com Chrome e Edge, foram cobertos dois usuários, nova aba, recarga, abertura por `window.open`, cópia de armazenamento reportando `reload`, HTTP sem Web Locks, logout isolado, 24 horas simuladas sem interação, histórico e fechamento/reabertura do navegador com restauração de sessão. A cópia de armazenamento não é uma certificação de todas as implementações do comando nativo “Duplicar aba”.

Referências de comportamento dos navegadores: [sessionStorage](https://developer.mozilla.org/en-US/docs/Web/API/Window/sessionStorage), [tipos de navegação](https://developer.mozilla.org/en-US/docs/Web/API/PerformanceNavigationTiming/type) e [Web Locks](https://developer.mozilla.org/en-US/docs/Web/API/Web_Locks_API).
