# Coleta de hardware

[English](../en/scan.md)

Use Python 3.11 ou superior no computador Linux que deseja examinar. Na raiz do clone, execute como usuário comum. A coleta funciona offline com a biblioteca padrão. A opção `-B` evita a gravação de bytecode pelo Python.

```sh
python -B -m nmlb
python -B -m nmlb --version
python -B -m nmlb scan --help
python -B -m nmlb --lang pt-BR scan -o -
python -B -m nmlb scan --label "PC de laboratório"
```

Consulte o [guia de instalação e menu](../../README.pt-BR.md). Use `scan --verbose` para ver identificadores e estados dos coletores na saída de erros. O JSON permanece igual.

As opções globais vêm antes de `scan`. A escolha de idioma segue a ordem `--lang en|pt-BR`, `NMLB_LANG` e localidade das mensagens, com inglês por padrão. Toda saída usa texto simples ou JSON, inclusive com `NO_COLOR` ou `--no-color`. Indícios de Android e Termux bloqueiam a coleta. Um ambiente proot pode ocultá-los. Nesse caso, anote os dados manualmente. Use [assess](assess.md) para interpretar o relatório. Use o [questionário manual](manual.md) no Linux ou Termux.

## Como ler o resultado

O resumo vai para stderr. Use `-o -` para receber JSON em stdout. Sem caminho explícito, o arquivo é `nmlb-report-YYYYMMDDTHHMMSSZ.json` na [biblioteca de relatórios](manual.md#encontrar-e-importar-relatórios), conforme o relógio UTC observado e com sufixo em caso de colisão. O rótulo opcional aceita até 80 caracteres. Evite dados pessoais e revise o arquivo antes de compartilhá-lo. Descrições de hardware podem identificar uma máquina. Nenhum relatório é enviado pela rede.

O [esquema MachineReport 0.1](../../schemas/machine-0.1.schema.json) define fatos tipados. Um valor detectado inclui a fonte em `via`. Um valor desconhecido é nulo e traz o motivo. Uma estimativa inclui a base de cálculo. Somente o questionário produz declarações manuais.

- Modelo, família, processadores lógicos e evidências positivas de recursos da CPU vêm de `/proc/cpuinfo` (até 4 MiB para os registros repetidos por processador). A ausência de uma flag deixa a capacidade desconhecida. Flags de virtualização sozinhas não comprovam disponibilidade operacional. A contagem física exige o par de identificadores de pacote e núcleo no sysfs para cada processador listado.
- RAM utilizável e swap vêm de `MemTotal` e `SwapTotal` em `/proc/meminfo`, em unidades de 1024 bytes. Swap zero é válido. A RAM instalada permanece desconhecida. As demais leituras têm limite de 64 KiB por arquivo.
- Fabricante, modelo e textos opcionais da BIOS vêm de atributos DMI selecionados. A identificação e a versão do sistema vêm de `os-release`, lido como dados. A versão e a arquitetura do kernel e a largura do processo Python descrevem o ambiente em execução.
- O armazenamento informa capacidade bruta em bytes a partir de setores de 512 bytes, tipo de mídia, barramento, removibilidade e modelo quando disponíveis. A coleta exclui partições, unidades ópticas, dispositivos virtuais como zram e regiões especiais MMC. O tipo do cartão distingue MMC de SD. Em MMC, o byte de pré-EOL e os dois bytes de vida útil permanecem separados e sem interpretação. A capacidade não mede o espaço livre.
- A observação do diretório EFI confirma inicialização UEFI neste ambiente. Sem essa evidência, o modo de inicialização fica desconhecido. A largura do firmware pode diferir da largura da CPU. O estado do Secure Boot permanece desconhecido porque esta versão ainda não tem um leitor validado de variáveis EFI.
- O tipo da fonte de alimentação identifica registros de bateria. Sem o atributo `present` legível, pode haver medições com presença física desconhecida. A retenção estimada é 100 × capacidade plena / capacidade de projeto. O cálculo exige unidades iguais (µWh ou µAh), capacidade de projeto positiva e capacidade plena entre zero e 150% da capacidade de projeto. O limite superior serve para verificar a plausibilidade. Sem capacidade de projeto, o percentual fica desconhecido. Esses dados não comprovam segurança física.
- A coleta cruza funções PCI de rede e vídeo com dispositivos físicos de rede e DRM. Vínculo de driver, estado do link e velocidade são observações distintas. O estado `unknown` do kernel vira `kernel_unknown`. O nome da interface sozinho não identifica Ethernet. Não há teste de conectividade. O relatório omite nomes de interfaces, endereços MAC e saídas brutas de comandos.

### Escopo e validação

`complete` cobre as fontes examinadas. Um dispositivo USB sem driver pode passar despercebido. `partial` indica cobertura incompleta e `unknown` indica que a enumeração estava indisponível. Uma lista vazia por si só não comprova ausência física. Um conjunto legível de fontes de alimentação sem bateria indica ausência dentro desse escopo. O estado do coletor também leva em conta atributos ausentes. Os IDs locais valem apenas para o relatório gerado.

O leitor segue links de diretórios em árvores selecionadas do sysfs, com limite de profundidade e descritores abertos durante a resolução. Arquivos de atributos e entradas do procfs recusam links simbólicos. Se o arquivo principal do sistema não puder ser lido diretamente, o leitor tenta `/usr/lib/os-release`. Além do esquema estrutural, o validador interno verifica IDs entre registros, coerência dos coletores, contagens de núcleos e cálculo da retenção. Use as duas camadas ao conferir dados importados.

**As consultas SMART ativas estão desabilitadas até a validação física do AC-29.** Nenhuma opção da CLI as habilita. Discos elegíveis examinados por usuário comum registram `permission_denied`. Executar como root não habilita a consulta. A indisponibilidade do resultado não indica a saúde do disco. O executor ATA inativo limita cada processo a 10 segundos e 1 MiB de saída combinada dentro do prazo compartilhado da coleta. A interpretação NVMe tem apenas testes sintéticos.

O coletor verifica o prazo compartilhado de 25 segundos antes e depois das leituras. Uma leitura em andamento no kernel pode atrasar a verificação. O relatório parcial com evidência retorna 0. O código 6 indica que nenhum fato de hardware foi detectado e o relatório foi produzido mesmo assim. Os demais códigos são 1 para falha interna, 2 para uso inválido, 4 para plataforma ou Python sem suporte, 5 para falha de saída e 130 para interrupção.

## Como salvar com segurança

Use `-o PATH` em um diretório local existente que pertença a você. Os diretórios ancestrais devem ser confiáveis e protegidos contra escrita pelo grupo e por outros usuários. Evite links simbólicos, `..`, diretórios temporários compartilhados e árvores do sistema. Para root, o diretório deve ser privado e pertencer a root. Arquivos novos usam modo 0600 ou mais restritivo e publicação atômica por link físico. Em caso de colisão, escolha outro nome. Use `--force` somente para substituir um relatório de máquina válido de sua propriedade com um único link. O arquivo anterior passa por validação antes da substituição, com limite de 2 MiB. A proteção não cobre alterações deliberadas por outro processo com o mesmo ID de usuário.

Se o sistema de arquivos não aceitar links físicos, salve localmente e copie manualmente. Com stdout, o redirecionamento e a proteção contra sobrescrita ficam sob sua responsabilidade. A publicação atômica não garante durabilidade após queda de energia. Uma interrupção abrupta pode deixar um arquivo temporário.

## Desenvolvimento

```sh
python -m venv .venv
.venv/bin/python -m pip install '.[dev]'
.venv/bin/python -m pytest -q
.venv/bin/ruff check .
.venv/bin/ruff format --check nmlb tests
```

Execute os testes em um clone confiável, pois os testes de saída criam ali um diretório temporário privado. Consulte o [registro da verificação local](../verification.md).
