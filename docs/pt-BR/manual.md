# Informar um computador manualmente

[English](../en/manual.md) · [Avaliação](assess.md) · [Gravação segura](scan.md#como-salvar-com-segurança)

Use quando o computador avaliado não puder executar o NMLB. Em um computador GNU/Linux com Python 3.11 ou superior, execute `nmlb manual` ou `python3 -B -m nmlb --lang pt-BR manual` em uma cópia confiável do projeto. O questionário funciona offline.

## Passo a passo

1. Execute `nmlb manual` ou escolha **2**. Responda sobre o computador que deseja avaliar. Pressione Enter ou digite `?` ou `Não sei` quando tiver dúvida. Escolha as opções pelos números. Digite `/q` para cancelar.
2. Consulte a etiqueta do produto e a ficha do processador. Por exemplo, selecione x86 e suporte a 64 bits apenas se confirmados. Pule campos desconhecidos. Evite números de série, nomes pessoais e identificadores de rede.
3. Informe a memória com unidade, por exemplo `4 GiB` instalados, ou digite apenas um número, como `4096`, e escolha a unidade na lista seguinte (`/q` também cancela ali). Pode pular a memória utilizável. Para a capacidade do disco, use a unidade exibida, como `32 GB` ou `29,1 GiB`. MB, GB e TB usam potências de 1000. MiB, GiB e TiB usam potências de 1024. Aceitam-se vírgula e ponto. Frações de byte são descartadas.
4. Conte apenas discos físicos que sabe descrever. Digite 0 e confirme a lista completa apenas se souber que não há discos. Ignore partições, zram e discos virtuais. Se houver dúvida, indique que a lista está incompleta. Um disco fixo com interface desconhecida não comprova que atende aos requisitos.
5. Informe separadamente o modo de inicialização e a largura da UEFI. Pule dados desconhecidos de bateria, Ethernet, Wi-Fi, vídeo e sistema operacional. Declarar um adaptador de rede não implica driver ou velocidade conhecidos.
6. Revise as respostas numeradas. Digite o número de uma pergunta para corrigi-la. Alterar a quantidade de discos reinicia as perguntas sobre eles. **S** salva. **A** salva e avalia em seguida. Informe um apelido opcional ou deixe em branco. Um nome como `PC do laboratório` ajuda a distinguir os relatórios.

As perguntas vão para stderr e as respostas vêm de stdin. Fim da entrada ou cancelamento antes de salvar retorna 2 e Ctrl+C retorna 130. Se a gravação falhar, as respostas são mantidas: digite um destino alternativo para tentar salvar o mesmo relatório, digite `R` para voltar à revisão numerada e corrigir uma resposta ou pare para manter o código de saída 5 sem avaliação. A avaliação só ocorre após uma gravação bem-sucedida; `--verbose` mostra seus detalhes técnicos. Todas as respostas podem ser desconhecidas. Nesse caso, concluir retorna 0 com aviso. O MachineReport manual não contém coletores nem hardware coletado automaticamente. A versão do Python identifica o ambiente da ferramenta. As declarações manuais permanecem sem confirmação física.

## Encontrar e importar relatórios

No Linux, o destino padrão de `scan` e `manual` é **Documentos/NMLB/reports**. O NMLB lê a entrada XDG_DOCUMENTS_DIR entre aspas no arquivo user-dirs.dirs em XDG_CONFIG_HOME ou ~/.config. Aceita caminhos absolutos e iniciados por $HOME/ sem executar comandos. Na ausência do arquivo, procura uma pasta Documents ou Documentos existente. Se Documentos estiver indisponível ou insegura, usa **~/NMLB/reports**. Gravar sem `-o` mostra a pasta exata da biblioteca (relativa a `~` quando possível) e o nome do arquivo, que é o mesmo destino reaberto pela opção **4**.

Só a gravação cria as subpastas do NMLB, com modo 0700 ou mais restrito. Uma biblioteca existente insegura é recusada. Nomes automáticos usam horário UTC e um sufixo numérico em caso de colisão. O apelido fica dentro do JSON. Destinos explícitos com `-o` seguem as verificações de segurança existentes. Use `--force` apenas para substituir intencionalmente um relatório de hardware válido em caminho explícito.

Escolha **4** para ver a pasta da biblioteca e os relatórios válidos nela. Cada item mostra o apelido separado do fabricante e do modelo (por exemplo, `PC do laboratório - Lenovo ThinkPad T480`), uma data UTC legível (`AAAA-MM-DD HH:MM UTC`) e a origem. Arquivos que não podem ser lidos ou validados são ignorados e contados, e apenas os itens válidos são numerados. Se a biblioteca estiver vazia, ela avisa, mostra a pasta e explica que é preciso salvar antes ou importar um arquivo. Enter ou `/q` volta ao menu. Pressione **I** para abrir um arquivo externo pelo caminho; a importação lê e valida o arquivo sem copiá-lo, um caminho inválido ou ausente avisa e pergunta de novo na própria tela, sem sair dela, Enter no pedido de caminho volta ao pedido de número, e `/q` ali sai da lista. Um relatório que muda após a listagem é tratado como inválido e a lista é refeita com nova numeração. Transfira os arquivos por conta própria após revisar o conteúdo. O NMLB não solicita permissões nem transfere arquivos automaticamente.

```sh
nmlb manual --label "PC do laboratório" -o machine.json
nmlb assess machine.json --verbose
nmlb assess machine.json --format json
```

Com `manual -o -`, apenas o JSON da máquina vai para stdout. A avaliação textual imediata segue para stderr. Redirecionar pelo shell deixa a proteção do arquivo sob sua responsabilidade. Use `--verbose` para ver evidências técnicas. A capacidade do disco não informa o espaço livre, a velocidade do link não mede a internet e o desgaste estimado da eMMC não prevê a vida útil restante.
