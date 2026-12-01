# AGENTS.md — Kruiser

## 1. Objetivo e prioridades

O Kruiser é um aplicativo de seleção de navegadores e perfis para abertura de URLs, com suporte a preferências padrão e regras de seleção automática. Deve ser rápido, leve, previsível e visualmente integrado ao ambiente gráfico em que é executado.

As prioridades de desenvolvimento são:

- Correção funcional e preservação dos comportamentos já aprovados.
- Inicialização rápida, especialmente quando não há necessidade de interação com o usuário.
- Simplicidade de implementação e baixo custo de manutenção.
- Uso idiomático dos recursos oficiais dos frameworks adotados pelo projeto.
- Consistência visual, animações naturais e atenção aos detalhes da interface.

Não introduza complexidade que não seja justificada por uma necessidade real. Uma solução menor, direta e correta é preferível a uma arquitetura genérica criada para cenários hipotéticos.

## 2. Antes de modificar o código

- Examine a versão atual do repositório, as instruções locais, a documentação, o `CMakeLists.txt` e os arquivos relacionados à tarefa. Não presuma que o código de um patch anterior ainda corresponde ao estado atual.
- Verifique o estado do Git e preserve alterações preexistentes do mantenedor. Não reverta, sobrescreva ou descarte trabalho alheio.
- Entenda o fluxo completo da funcionalidade antes de alterar sua implementação: inicialização, estado, interface, persistência e efeitos colaterais pertinentes.
- Identifique a causa raiz do problema. Não aplique correções superficiais que apenas ocultem sintomas.
- Procure componentes, funções, propriedades e mecanismos já existentes que possam resolver o problema sem duplicação.
- Confirme a disponibilidade das APIs na versão dos frameworks efetivamente utilizada pelo projeto. Quando houver dúvida, consulte a documentação oficial e, se necessário, o código-fonte upstream.

As decisões mais recentes e explícitas do mantenedor prevalecem sobre decisões históricas. Não reintroduza uma abordagem anteriormente rejeitada. Se o código atual divergir de um requisito deste arquivo, investigue a divergência antes de assumir que se trata de um bug.

## 3. Qualidade e escopo das alterações

- Resolva o problema da forma mais simples possível, respeitando a arquitetura e as convenções existentes.
- Prefira recursos nativos, APIs públicas e componentes oficiais a gambiarras, comportamentos simulados e implementações artesanais desnecessárias.
- Reutilize componentes reais, não apenas reproduções aproximadas de sua aparência.
- Evite duplicação de lógica, estados redundantes, flags auxiliares sem necessidade, temporizadores arbitrários, encadeamentos artificiais de callbacks e abstrações sem benefício concreto.
- Não acrescente dependências ou eleve requisitos mínimos de versões sem necessidade demonstrada.
- Mantenha a lógica de negócio e a apresentação nas camadas apropriadas, conforme a arquitetura existente.
- Preserve a compatibilidade das preferências, regras e demais configurações persistidas. Caso uma mudança de formato seja necessária, trate explicitamente sua compatibilidade ou migração.
- Não misture correções funcionais com reformatações extensas, renomeações cosméticas ou refatorações não relacionadas.
- Remova código tornado obsoleto pela própria alteração, sem fazer limpezas abrangentes fora do escopo.
- Comente o motivo de decisões não óbvias, não o que o código já expressa claramente.

Ao revisar uma implementação, procure ativamente erros introduzidos pela própria alteração, inclusive fora da função modificada. Audite os fluxos que a chamam, as dependências afetadas e os casos de borda. Não se limite a verificar se o diff parece plausível.

## 4. Inicialização e desempenho

O caminho de abertura automática de uma URL deve ter o menor custo possível. Quando uma regra ou preferência válida determina o navegador e o perfil sem exigir interação, evite inicializar recursos necessários exclusivamente ao seletor gráfico.

- Não carregue, construa ou consulte antecipadamente elementos que não sejam necessários à operação em curso.
- Avalie especialmente a necessidade de inicialização da interface, descoberta de navegadores e perfis, leitura de configurações e outras operações de I/O no caminho rápido.
- Evite trabalho duplicado, esperas artificiais, inicializações redundantes e processamento desnecessário antes de abrir o navegador.
- Não introduza caches, threads ou mecanismos assíncronos apenas por presumir que melhorarão o desempenho. Meça e justifique a necessidade.
- Preserve a semântica de seleção, o tratamento de falhas e a precedência das regras. Otimizações não podem alterar silenciosamente o resultado.
- Compare medições antes e depois de alterações relevantes, utilizando a mesma compilação, ambiente, URL e configuração sempre que possível.

Referência histórica fornecida pelo mantenedor para uma URL que corresponde a uma regra de abertura direta:

```sh
time kruiser https://pje.tjpi.jus.br/
```

Resultado observado: `0,10s user`, `0,01s system`, `97% cpu`, `0,116 total`.

Esse resultado é uma referência de desempenho, não um limite universal ou uma medição da versão atual. Uma regressão relevante deve ser investigada com medições reproduzíveis, distinguindo o tempo do processo Kruiser do tempo de inicialização do navegador.

### Ctrl+Shift — implementação protegida

A implementação existente do atalho `Ctrl+Shift` foi considerada suficientemente minimalista pelo mantenedor.

**Não altere, refatore, substitua nem complique sua implementação sem solicitação explícita do mantenedor.** Isso inclui alterações feitas sob o pretexto de otimizar a inicialização, uniformizar a arquitetura ou corrigir uma funcionalidade não relacionada. Preserve também seu comportamento e sua interação com a seleção automática.

## 5. Regras de interface

### Princípios gerais

- Utilize os componentes e mecanismos oficiais do framework gráfico empregado pelo projeto.
- Mantenha a aparência coerente entre telas, incluindo ícones, avatares de perfil, espaçamento, tipografia e estados visuais.
- Não use soluções que dependam de dimensões fixas arbitrárias, cálculos frágeis de layout ou atrasos artificiais quando houver mecanismo nativo adequado.
- Separe visibilidade de disponibilidade: ocultar um controle não significa desabilitá-lo.
- Preserve foco, navegação por teclado e comportamento correto durante transições.
- Mantenha os textos da interface em inglês, seguindo as convenções existentes de tradução e localização.

### Seleção de navegador e perfil

Respeite as seguintes condições para as duas opções relacionadas a navegador e perfil padrão:

| Estado da interface | `Always open links…` | `Always use the … profile…` |
| --- | --- | --- |
| Seleção de navegador, sem navegador efetivamente selecionado | Oculta | Oculta |
| Seleção de navegador, com navegador efetivamente selecionado | Visível | Oculta |
| Seleção de perfil, sem perfil efetivamente selecionado | Visível | Oculta |
| Seleção de perfil, com perfil efetivamente selecionado | Visível | Visível |

**Ambas as checkboxes devem permanecer habilitadas (`enabled`), independentemente de sua visibilidade.** Não confunda seleção efetiva com foco, hover ou seleção presumida.

Para a opção de perfil padrão, utilize a redação aprovada, substituindo os nomes pelos valores correspondentes, conforme aplicável:

`Always use the <profile> profile to open links with <browser>`

Não retorne à formulação anteriormente rejeitada `Make this profile the default…`.

### Animações e redimensionamento

- As transições entre seleção de navegador e seleção de perfil devem ser fluidas e coerentes com o estado de origem e de destino.
- A transição do texto do título (`Choose a browser` / `Select a profile`) deve seguir a direção de cima para baixo, conforme solicitado pelo mantenedor.
- O redimensionamento deve ocorrer na direção esperada: ao aumentar, não diminuir antes de aumentar; ao diminuir, não aumentar antes de diminuir.
- Evite saltos, movimentos intermediários desnecessários dos botões, oscilações e conflitos entre animações e layouts.
- Trate transições rápidas ou interrompidas sem deixar a interface em estado inconsistente.
- Não dispare novamente animações de abertura apenas porque a janela perdeu e recuperou o foco.
- Resolva a origem dos problemas de layout e de estado, em vez de mascará-los com animações adicionais ou timers.

### Regras de seleção automática

- Uma regra desativada deve ficar inteiramente acinzentada, oferecendo feedback visual inequívoco. Não acinzente somente o controle de ativação.
- Nos formulários de criação e edição de regras, a combobox de navegadores deve apresentar o ícone de cada navegador.
- A combobox de perfis deve apresentar os mesmos avatares circulares com iniciais utilizados na tela de seleção de perfil, com aparência idêntica. Reutilize o componente correspondente, em vez de criar uma imitação visual.
- Não coloque `Browser default profile` como primeira opção da combobox de perfis. Preserve a ordem e a semântica aprovadas no código atual; não invente uma nova opção padrão sem solicitação.
- Preserve a distinção entre navegador padrão, perfil padrão e associação por regra. Não modifique a precedência ou o algoritmo de correspondência sem que isso faça parte da tarefa.
- A terminologia da interface deve comunicar claramente que as regras associam endereços a navegadores e perfis para seleção automática. Não reintroduza `Link routing`, expressão rejeitada pelo mantenedor. Não adote um novo nome definitivo apenas porque foi discutido como alternativa.

### Página About

- O comportamento solicitado mais recente é ocultar o cabeçalho inteiro durante a exibição de About, com recolhimento animado para cima, e restaurá-lo ao sair.
- Não substitua essa abordagem por ocultação isolada do texto da URL, esvaziamento da URL ou outro artifício anteriormente abandonado.
- Preserve a integridade do layout, incluindo o menu hambúrguer.
- Acionar About repetidamente enquanto a página já está aberta não deve empilhar novas instâncias. A abertura deve ser idempotente.
- Perder e recuperar o foco com About aberto não deve reproduzir a animação de entrada.

## 6. Compilação, instalação e validação

O projeto utiliza CMake. Consulte a documentação e a configuração existentes para determinar os comandos, opções, dependências e diretórios corretos de compilação.

- Verifique referências a arquivos, recursos, componentes gráficos, alvos e regras de instalação sempre que adicionar, mover, renomear ou remover arquivos.
- Garanta que alterações de código e recursos estejam acompanhadas das modificações necessárias no sistema de build, quando aplicável.
- Não considere uma compilação bem-sucedida prova de que a instalação funciona. Valide também o processo de instalação quando a mudança puder afetá-lo, preferencialmente em um destino de teste isolado.
- Não deixe caminhos para arquivos inexistentes nas regras de instalação do CMake. Esse tipo de regressão já ocorreu no projeto.
- Não execute instalações privilegiadas, não altere configurações do sistema e não modifique os perfis reais de navegadores apenas para testar uma alteração, sem autorização.

Execute os testes existentes e as verificações pertinentes à tarefa. Quando não houver teste automatizado ou ambiente gráfico disponível, forneça um roteiro manual específico e declare o que não pôde ser verificado.

### Cenários de regressão a considerar

Selecione os cenários afetados pela alteração, sem transformar uma correção pequena em uma auditoria indiscriminada:

- Abertura direta por regra, sem exibir o seletor quando ele for dispensável.
- URLs sem regra correspondente e comportamentos com preferências padrão.
- Regras ativadas e desativadas; navegadores e perfis ausentes ou indisponíveis.
- Preservação da implementação e do comportamento de `Ctrl+Shift`.
- Seleção e deseleção de navegador e perfil; visibilidade e estado habilitado das checkboxes.
- Persistência de preferências e regras após reiniciar o aplicativo.
- Criação e edição de regras, ícones de navegadores e avatares de perfis.
- Transições entre telas em ambas as direções, inclusive quando interrompidas.
- Abertura repetida de About, retorno à tela anterior e mudanças de foco.
- Compilação, instalação e desempenho de inicialização, quando pertinentes.

## 7. Patches e entrega do trabalho

- Quando solicitado um patch, produza um diff aplicável à versão de referência fornecida. Inclua todas as alterações necessárias, inclusive nos arquivos de build e recursos.
- Quando houver um checkout disponível, examine o diff final e execute verificações pertinentes, como `git diff --check`. Para patches destinados a uma árvore-base disponível, valide a aplicabilidade com `git apply --check` sobre essa base.
- Não inclua arquivos gerados, artefatos de compilação, configurações pessoais ou mudanças não relacionadas.
- Não faça commits, pushes ou publicações sem solicitação explícita.
- Não apresente uma alteração como concluída quando ela estiver incompleta ou depender de arquivos ausentes.

Na resposta ao mantenedor, comunique de forma objetiva:

1. A causa do problema ou a motivação técnica da alteração.
2. O que foi modificado e por quê.
3. Os testes efetivamente executados e seus resultados.
4. Limitações de validação, riscos remanescentes e decisões relevantes tomadas sem orientação explícita.

Não afirme ter compilado, instalado, executado, medido ou validado visualmente algo que não foi efetivamente verificado. Se uma API ou solução ainda não foi confirmada, identifique essa incerteza.

## 8. Convenções e autonomia

Comunique-se com o mantenedor em português, mantendo os termos técnicos e os textos da interface em inglês quando apropriado. Para identificadores, comentários, documentação de código e mensagens de commit, siga as convenções já utilizadas no repositório.

Tome autonomamente decisões locais, simples e reversíveis que sejam necessárias para cumprir a tarefa. Não amplie o escopo nem altere comportamentos estabelecidos apenas por preferência pessoal. Mudanças de arquitetura, dependências, semântica de configuração e outros contratos relevantes devem ser justificadas e não realizadas incidentalmente.

Este arquivo estabelece princípios de manutenção e comportamentos conhecidos; não substitui a leitura do código atual nem autoriza implementar funcionalidades históricas fora da tarefa solicitada. Em caso de dúvida, prefira preservar o comportamento existente e explicitar a questão ao mantenedor.
