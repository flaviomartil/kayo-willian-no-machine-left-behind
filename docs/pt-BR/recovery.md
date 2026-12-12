# Procedimentos de recuperação

[English](../en/recovery.md) · [Coleta de hardware](scan.md) · [Entrada manual](manual.md) · [Avaliação](assess.md)

O NMLB inspeciona um computador e registra o que encontra. Não repara hardware, recupera arquivos, verifica ou repara sistemas de arquivos, apaga discos, particiona discos, restaura backups nem instala sistema operacional. Inspeção, reparo e instalação são decisões separadas, cada uma com suas verificações.

## Ordem da recuperação

1. **Proteja os dados.** Faça backup dos arquivos importantes em armazenamento separado e conhecido como bom; verifique os backups antes de mexer em qualquer coisa.
2. **Inspecione.** Inicialize por um pendrive live GNU/Linux confiável, ou use um ambiente Linux instalado adequado; execute o NMLB; ou registre hardware conhecido manualmente. A inspeção do NMLB não modifica o que está sendo verificado.
3. **Decida.** Leia achados críticos, fatos inconclusivos e verificações operacionais; identifique o que realmente falhou. Um resultado de inspeção não é, por si só, reparo nem instalação.
4. **Repare ou instale separadamente.** Só depois de backups, mídia verificada, alvo confirmado e plano claro. Faça nova coleta depois e verifique os dados.

## Cuidados com backup

- Copie arquivos importantes, documentos, chaves e outros dados irrestauráveis para armazenamento separado e conhecido como bom antes de resgate, reparo, instalação, particionamento ou verificações no disco. Não guarde o único backup no disco que será verificado.
- Confira se os backups contêm o que devem e, quando for importante, teste a restauração. Backup não verificado não é proteção.
- Gravar uma imagem GNU/Linux em um pendrive apaga esse pendrive; confirme que não há dados a preservar. Não use disco de backup, nem disco que contenha a única cópia, como pendrive live ou alvo de instalação.
- Não grave, reformate, restaure por cima nem execute recuperação invasiva em disco suspeito enquanto ele contiver a única cópia. Primeiro, quando for seguro, copie dados legíveis para armazenamento conhecido como bom; recuperação física de dados ou trabalho em disco com falha exige orientação específica e uma cópia, não experimentos no original.
- Capacidade informada pelo NMLB não é espaço livre, prova de saúde nem backup. A saúde do disco costuma ficar desconhecida; consultas SMART ativas estão desabilitadas. Achados como `smart_failed`, `disk_failure`, `pending_sectors`, `reallocated_sectors`, `urgent`, `exceeded`, `not_recommended`, e alertas de saúde pedem backup; `wear` informa vida estimada consumida; veredito `candidate` não prova segurança.
- Mantenha backups e pendrive live separados. Sessões live costumam ser temporárias; copie relatórios salvos ou dados recuperados antes de encerrar. Confirme quais discos montados contêm a única cópia antes de executar qualquer coisa que grave.

## Prepare um pendrive live GNU/Linux confiável

### Verificações básicas

- **Fonte da imagem.** Escolha uma distribuição GNU/Linux confiável, adequada à CPU, firmware, armazenamento, rede e demais hardwares deste computador, e que forneça Python 3.11 ou superior se pretende executar o NMLB. Obtenha a imagem somente da fonte oficial da distribuição; use uma versão atual, sem alterações, para a arquitetura correta.
- **Integridade da imagem.** Verifique a imagem baixada contra checksums ou assinatura publicados pela distribuição; em assinaturas, verifique a chave de assinatura por canal independente confiável. Não confie em checksums servidos pelo mesmo download comprometido. Rejeite imagem com checksum ou assinatura incompatível.
- **Confiança no NMLB.** Execute o NMLB somente de cópia confiável do projeto ou pacote instalado confiável; revise modificações locais; não execute scripts desconhecidos nem comandos copiados sem conferir contra os seus dados.
- **Pendrive.** Use um pendrive funcional com capacidade suficiente; verifique proteção física contra gravação; confirme que tudo nele pode ser apagado; confira se pode ser apagado com segurança. Use um segundo disco removível conhecido como bom para backups e relatórios, não o pendrive live.
- **Alvo da gravação.** No computador de preparação, liste os discos primeiro (por exemplo `lsblk`); desmonte partições no pendrive; identifique exatamente qual dispositivo é o pendrive. Confirme o dispositivo novamente antes de gravar: escolher um disco interno ou disco de backup apagaria esse disco. Use o gravador de imagem recomendado pela distribuição, ou ferramenta oficial, com verificação após gravação quando disponível; aguarde o término; execute `sync`. A verificação da mídia no ambiente live pode conferir o que foi gravado.
- **Teste de boot.** Inicialize a sessão live em modo somente inspeção, não instalação. Confirme que ela inicializa no computador alvo antes de depender dela.

### Prepare o computador alvo

- Conclua os backups; desconecte periféricos desnecessários; conecte à rede elétrica ou bateria carregada.
- Registre configurações atuais de firmware que possa precisar alterar. Se precisar ajustar opções de inicialização, mude só o necessário: ordem de boot ou menu de boot de uma vez; Secure Boot conforme exigido pela distribuição live; modo legado/CSM somente se inevitável e suportado; Fast Boot desligado durante o diagnóstico. Restaure os originais depois. Teclas e nomes exatos variam conforme o firmware.
- Selecione boot por USB, escolha **Try / Live** ou equivalente, não **Install**, e inicie a sessão live. Escolha kernel ou modo seguro adequado ao hardware. Não execute instalador, formatador de disco, modo de recuperação que grave, nem ferramenta de reparo só para testar o NMLB. Mantenha persistência desligada salvo necessidade deliberada; sessão confiável somente leitura ou de inspeção é mais segura.
- Dentro da sessão live, confirme que não está no sistema instalado. Verifique `python3 --version` para Python 3.11 ou superior. Verifique `uname -m`, montagens de armazenamento e quais discos contêm a única cópia antes de gravar qualquer coisa. O próprio NMLB não exige rede, pacotes de terceiros nem acesso à internet. Mantenha backups e relatórios em armazenamento separado conhecido como bom.

### Verificações básicas antes e depois

- Pendrive gravado com sucesso; dispositivo correto foi gravado; checksums ou assinatura verificados; proteção contra gravação removida; imagem verificada; alvo com energia correta; modo UEFI ou BIOS compatível; situação do Secure Boot conhecida; disco alvo não selecionado para instalação; backups completos; sessão live inicializada; Python 3.11+ disponível; origem do NMLB confiável; destino de saída separado e seguro.

## Execute o NMLB em um ambiente Linux adequado

### Ambiente adequado

- **GNU/Linux**, não Android. O NMLB rejeita outras plataformas. Sessão live por USB confiável, Linux de resgate ou computador GNU/Linux instalado servem; execute como usuário comum, não root. Kernel e drivers do ambiente live determinam quais hardwares podem ser vistos; hardware desabilitado no firmware, drivers ausentes ou limitações da imagem live podem ocultar fatos.
- **Python 3.11 ou superior** na máquina que executa o NMLB. Nenhum pacote adicional em execução é necessário.
- O hardware a inspecionar deve estar no computador alvo, ligado e visível a este ambiente Linux. Computador que não inicializa, não tem sistema utilizável, ou não tem Python 3.11 pode ser documentado [manualmente](#registre-hardware-conhecido-manualmente). O NMLB não inspeciona computador que não consegue iniciar nenhum ambiente Linux.
- Na raiz de cópia confiável, execute `python3 -B -m nmlb`; com pacote instalado, use `nmlb`. Funcionar offline é normal.

### Comandos de inspeção

```sh
nmlb check
nmlb check --verbose
nmlb check --format json
nmlb check -o assessment.txt
nmlb scan -o machine.json
nmlb assess machine.json
nmlb assess machine.json --format json
nmlb --lang pt-BR check
nmlb --lang en check
```

Na raiz do clone confiável, substitua `nmlb` por `python3 -B -m nmlb`. Opções globais como `--lang en|pt-BR` vêm antes do comando. `nmlb check` coleta uma vez e avalia em memória, imprimindo uma avaliação; só grava relatório se receber `-o CAMINHO`, e nesse caso salva a **avaliação**. `nmlb scan -o CAMINHO` salva um **MachineReport**; `nmlb assess CAMINHO` avalia relatório salvo sem coletar deste computador; `nmlb assess CAMINHO --format json` produz AssessmentReport. `nmlb scan -o -` imprime JSON da máquina em stdout; `nmlb assess - < machine.json` lê de stdin. Redirecionar pelo shell deixa as proteções de saída segura do NMLB; prefira `-o CAMINHO`. Quer inventário separado? Use `nmlb scan -o machine.json`, depois `nmlb assess machine.json`.

### Grave relatórios com segurança

- Salve em diretório local privado existente que pertença a você, em armazenamento separado conhecido como bom quando possível; revise o JSON antes de compartilhar. Descrições de hardware podem identificar; o NMLB omite nomes de interfaces, endereços MAC e saídas brutas de comandos, e a coleta exclui números de série, mas outros campos ainda podem revelar detalhes da máquina. Não coloque informações pessoais em rótulos ou notas. Nenhum relatório é enviado pela rede.
- Siga as [regras de gravação segura](scan.md#como-salvar-com-segurança): diretórios ancestrais confiáveis; sem links simbólicos, `..`, diretórios temporários compartilhados ou árvores do sistema; escolha nome novo; use `--force` apenas intencionalmente em relatório válido de sua propriedade. Arquivos temporários da sessão live ou na memória podem desaparecer ou não pertencer ao alvo; copie saída verificada para armazenamento seguro. Confira espaço disponível e dispositivos montados antes.
- Revise `collectors`, cobertura `partial` ou `unknown`, `missing_facts`, achados críticos, alertas e `checks`. `complete` cobre apenas fontes examinadas. Uma lista vazia por si só não comprova ausência física; `partial` indica cobertura incompleta; `unknown` indica que a enumeração estava indisponível. Dispositivo USB sem driver pode passar despercebido. `nmlb check` retorna 6 quando nenhum fato de hardware foi detectado; ainda leia a saída.

### O que a inspeção pode e não pode mostrar

- O NMLB lê fatos de máquina, CPU, memória, armazenamento, firmware, bateria, rede, vídeo e sistema expostos pelo ambiente Linux iniciado; origem e incerteza são registradas; valores podem ser `detected`, `manual`, `estimated` ou `unknown`. Nada é inventado para preencher lacunas. Fatos de sistema e hardware descrevem este ambiente live ou instalado, não necessariamente um SO no disco interno.
- Não mede espaço livre, testa gravação, executa teste de memória, verifica ou repara sistemas de arquivos, consulta saúde SMART ativa, testa conectividade, comprova segurança física, prova vida útil restante, testa desempenho nem confirma compatibilidade. Capacidade do disco não é espaço livre; valores de vida eMMC são estimativas, não previsão de data de falha; vínculo de driver não prova velocidade de link, velocidade de internet nem sucesso sob carga. (As consultas SMART ativas seguem desabilitadas até validação física; a coleta informa saúde desconhecida ou `permission_denied` quando aplicável.)
- `checks` lista verificações operacionais; `missing_facts` lista impedimentos. A avaliação faz triagem dos perfis documentados do instalador Debian 13 amd64 contra fatos conhecidos; `candidate` significa que as comparações iniciais documentadas do NMLB não encontraram impedimento, não que algo foi instalado ou reparado; `limited` indica limitações conhecidas; `not_evaluable` indica falta de fatos ou referências; `not_recommended` indica CPU incompatível, falha de disco ou outro impedimento explícito; vereditos não são verificação física. Confira espaço livre, swap, mídia de boot, suporte ao hardware, serviço de rede, carga real, saúde do disco, backups, `missing_facts` e `checks` separadamente.

## Registre hardware conhecido manualmente

Use `nmlb manual`, ou escolha **2** no menu, quando o alvo não puder executar NMLB, não inicializar, não tiver pendrive live adequado, não tiver GNU/Linux ou Python 3.11+, ou quando os fatos vierem de etiqueta de produto, manual do usuário, comprovante de compra ou outras notas confiáveis. O próprio `nmlb manual` exige computador GNU/Linux adequado com Python 3.11+; não exige que o alvo execute NMLB. Pode rodar em outro computador; **responda sobre o computador alvo**. Se não houver nenhum ambiente Linux adequado, anote em papel ou celular e informe depois; não invente dados.

```sh
nmlb manual -o machine.json
nmlb assess machine.json
nmlb manual --label "PC do laboratório" -o machine.json
nmlb --lang pt-BR manual -o machine.json
```

- Consulte fabricante e modelo na etiqueta; ficha do processador; memória instalada e memória utilizável, se souber, com unidades corretas; capacidade dos discos com a unidade exibida; tipo do disco, interface (SATA/ATA, NVMe, eMMC, SD, USB, Outra), disco fixo ou removível; UEFI ou BIOS, largura da UEFI, bateria, Ethernet, Wi-Fi, vídeo e sistema somente quando conhecidos.
- Informe apenas fatos que sabe. Pressione **Enter** ou digite `?` quando tiver dúvida; digite `/q` para cancelar. `Não sei` / `Nao sei` também significam desconhecido. Pule campos desconhecidos; nunca chute; evite números de série, nomes pessoais e identificadores de rede. Apelido deve ser descritivo e sem informação pessoal.
- Unidades de memória e disco seguem [entrada manual](manual.md): MB, GB e TB usam potências de 1000; MiB, GiB e TiB usam potências de 1024; capacidade do disco não precisa usar a mesma unidade da RAM. Frações de byte são descartadas. Aceitam-se vírgula e ponto.
- **Discos.** Conte apenas discos físicos que sabe descrever. Ignore partições, zram, discos virtuais e unidades ópticas. Digite `0` somente se sabe que não há discos, com lista completa; indique lista incompleta se houver dúvida. Disco fixo com interface desconhecida não prova que atende aos requisitos. No `nmlb manual`, fatos de `health` do disco permanecem desconhecidos; confira a saúde separadamente. O NMLB não infere saúde a partir de capacidade.
- **CPU.** Famílias são x86 (inclui x86-64), ARM, RISC-V ou Outra; marque suporte a 64 bits somente se confirmado. Um processo Python de 32 bits não exclui CPU de 64 bits.
- **Firmware e boot.** Registre BIOS ou UEFI separadamente da largura da UEFI. `nmlb manual` não pergunta sobre Secure Boot; deixe desconhecido no NMLB e confira no firmware quando preparar instalação. O modo de inicialização deve refletir o alvo, não o computador que responde ao questionário.
- Revise respostas numeradas; digite número para corrigir; alterar quantidade de discos reinicia as perguntas sobre eles. **S** salva; **A** salva e avalia. Informe apelido opcional ou deixe em branco. Fim da entrada ou cancelamento antes de salvar retorna 2; Ctrl+C retorna 130. Todas as respostas podem ser desconhecidas; relatório concluído com tudo desconhecido retorna 0 com aviso. Digite `/q` para cancelar.
- MachineReport manual não contém saída de coletores nem hardware coletado automaticamente. Fatos são declarações suas, não hardware verificado. `nmlb assess` aplica as mesmas regras aos fatos conhecidos mas não preenche lacunas `not_evaluable`; vereditos são tão confiáveis quanto suas conferências nas fontes. Siga [gravação segura](scan.md#como-salvar-com-segurança); revise o arquivo antes de compartilhar. Salve relatórios manuais separados dos relatórios de coleta; preserve os originais.

## Inspeção vs. reparo vs. instalação

### Inspeção: achados sem modificação pelo NMLB

- **Inspeção NMLB.** `check`, `scan`, `manual`, `assess`, escolhas **1-4** do menu, saída detalhada, saída JSON e relatórios salvos registram ou avaliam fatos. `nmlb check` só grava arquivo se receber `-o CAMINHO`; `-o CAMINHO` em `check` salva avaliação. `nmlb scan` grava JSON de máquina; `nmlb manual` grava JSON informado pelo usuário; `nmlb assess` lê relatório; `-o` em avaliação salva avaliação, não altera o sistema. Formato de saída, rótulos e idioma mudam o relatório, não o estado da máquina.
- **Sem reparo nem instalação.** NMLB não altera ajustes de hardware, firmware, BIOS/UEFI, ordem de boot, Secure Boot, partições, sistemas de arquivos, pacotes instalados, bootloaders, sistema instalado, discos ou backups. Inicializar pendrive live só inicia outro ambiente Linux; não é reparo. Escolha inspeção live, não instalador; evite opções de recuperação que montem ou modifiquem discos em leitura e escrita, ou restaurem algo, salvo plano de recuperação separado com backup verificado.
- **Limites.** Inspeção limpa ou `candidate` não prova segurança de dados, saúde do disco, segurança física, restaurabilidade, possibilidade de instalar SO nem confiabilidade futura. Pare a inspeção se backups estiverem incompletos ou houver disco com a única cópia.

### Reparo: corrigir o que a inspeção encontrou, separadamente

- **Plano explícito separado.** Achado `critical`, `warning`, `smart_failed`, `disk_failure`, `urgent`, `exceeded`, `wear`, `pending_sectors`, `reallocated_sectors`, `unbound`, `health`; veredito `limited`, `not_recommended`, `not_evaluable`; ou item pendente em `checks` pede investigação, não reparo automático. Revise evidências; confira logs; confirme causa raiz; verifique definição do fabricante; distinga falha de hardware de problema de driver, configuração, energia, firmware, cabo, conector, montagem, sistema de arquivos, SO ou carga.
- **Backups primeiro.** Verifique backups; preserve originais; evite novas tentativas invasivas no disco suspeito; mantenha pendrive live separado. Falha física de disco suspeita pede parar de depender da unidade e considerar substituto conhecido como bom ou recuperação profissional; não execute reparo invasivo na única cópia. Percentual de retenção de bateria não é segurança elétrica; confira saúde da bateria só com procedimentos seguros.
- **O NMLB não faz.** Reencaixar módulos de RAM, limpar contatos, substituir componentes com falha, substituir discos, reparar baterias, reparar ventoinhas ou fontes, alterar BIOS/UEFI, restaurar arquivos, clonar discos, executar `fsck`, reparar sistema de arquivos, verificar arrays, reinstalar pacotes, reconstruir bootloader, restaurar snapshots, recuperar arquivos apagados, testar segurança física, nem testes SMART curtos/longos. Trabalho físico exige desligar, cuidados de segurança, peças corretas e instruções do fabricante. Resgate de software exige procedimento verificado e reversão próprios. Depois do reparo, execute NMLB novamente, verifique dados restaurados e cargas normais; mantenha registro.

### Instalação: colocar um SO no disco, separadamente

- **Não é veredito NMLB.** `check`, `scan`, `assess`, `manual`, vereditos `candidate`, `limited`, `not_evaluable`, `not_recommended`, perfis `light_desktop`, `light_server`, distribuição `debian13` não instalam nem escolhem nada. NMLB não tem instalação automática. O NMLB faz triagem do instalador documentado Debian 13 amd64 para RAM inicial, capacidade bruta, arquitetura de CPU, suporte a 64 bits, evidência de modo de inicialização e impedimentos conhecidos; não executa Debian nem outro instalador.
- **`candidate` ainda exige verificação.** Espaço livre; swap; mídia não Live; `free_space`; `swap`; `non_live`; `drivers`; `connectivity`; `workload`; `boot`; `health`; `inventory`; `usable_ram`; `network_driver` (`light_server`); `firmware.uefi32_media` quando a largura da UEFI é 32; impedimentos `cpu.*`, `memory.*`, `storage.*`, `firmware.*`, `catalog.*`; saúde do disco; backups; segurança física; suporte de hardware do fabricante; drivers do kernel atual; atualizações de firmware; requisitos de carga; vida útil restante; confiabilidade; restaurabilidade. Consulte [avaliação](assess.md); `checks` e `missing_facts` nomeiam pendências; esta lista não é permissão para instalar.
- **Checklist de instalação separada.** Confirme backups restaurados; escolha distribuição, versão, edição e arquitetura; verifique **mídia de instalação não Live** confiável; confira UEFI ou BIOS, largura da UEFI, Secure Boot e legado/CSM; confira CPU de 64 bits e suporte de drivers; confira saúde do disco; confira espaço disponível; planeje partições, sistemas de arquivos, swap, criptografia, localização do bootloader; escolha tipo de instalação; proteja dados existentes.
- **Confirme o disco alvo.** Liste discos; verifique nome do dispositivo, tamanho, modelo e conteúdo; confirme que nada mais contém o único backup ou a única cópia; confirme qual disco será apagado, reformatado, reutilizado, ou receberá arquivos; escolha dual boot só com plano de partições verificado; exija confirmação explícita; não aceite padrões no disco errado. Instalar em um disco apaga ou reescreve o que o instalador escolhido informar; a inspeção live não fez isso.
- **Condições.** Os requisitos documentados do instalador Debian referenciados pelo NMLB pressupõem swap e mídia de instalação não Live; `light_server`, sem ambiente gráfico, usa instalador textual. RAM mínima e recomendada e limiares de capacidade bruta são apenas triagem inicial do NMLB, não checklist completo. Confira rede somente se o instalador escolhido precisar; inspeção offline do NMLB não testa rede.
- **Depois da instalação.** Inicialize, verifique hardware, restaure de backups verificados em alvos confirmados, verifique dados, teste cargas; execute NMLB no sistema instalado ou pendrive live; mantenha dados originais seguros até concluir a verificação.
