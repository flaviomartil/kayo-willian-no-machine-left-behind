# First Scan · Etapa 1

[English](../en/scan.md)

Use Python 3.11 ou superior no computador Linux que deseja examinar. Na raiz do clone, execute como usuário comum. A coleta funciona offline com a biblioteca padrão. A opção `-B` evita a gravação de bytecode pelo Python.

```sh
python -B -m nmlb
python -B -m nmlb --version
python -B -m nmlb scan --help
python -B -m nmlb --lang pt-BR scan -o -
python -B -m nmlb scan --label "PC de laboratório"
```

Para instalar opcionalmente, execute `python -m venv .venv` e `.venv/bin/python -m pip install .`. Depois use `.venv/bin/nmlb --help`. A instalação pode precisar de acesso às dependências de compilação.

As opções globais vêm antes de `scan`. A escolha de idioma segue a ordem `--lang en|pt-BR`, `NMLB_LANG` e localidade das mensagens, com inglês por padrão. Toda saída usa texto simples ou JSON, inclusive com `NO_COLOR` ou `--no-color`. Indícios de Android e Termux bloqueiam a coleta. Um ambiente proot pode ocultá-los. Nesse caso, anote os dados manualmente. Esta etapa não inclui questionário nem comando de avaliação.

## Como ler o resultado

O resumo vai para stderr. Use `-o -` para receber JSON em stdout. Sem caminho explícito, o arquivo é `nmlb-report-YYYYMMDDTHHMMSSZ.json` no diretório atual, conforme o relógio UTC observado. O rótulo opcional aceita até 80 caracteres. Evite dados pessoais e revise o arquivo antes de compartilhá-lo. Descrições de hardware podem identificar uma máquina. Nenhum relatório é enviado pela rede.

O [esquema MachineReport 0.1](../../schemas/machine-0.1.schema.json) define fatos tipados. Um valor detectado inclui a fonte em `via`. Um valor desconhecido é nulo e traz o motivo. O esquema reserva declarações manuais e estimativas com base de cálculo. Esta coleta gera apenas fatos detectados e desconhecidos.

- Modelo, família, processadores lógicos e evidências positivas de recursos da CPU vêm de `/proc/cpuinfo` (até 4 MiB para os registros repetidos por processador). A ausência de uma flag deixa a capacidade desconhecida. Flags de virtualização sozinhas não comprovam disponibilidade operacional. A contagem física exige o par de identificadores de pacote e núcleo no sysfs para cada processador listado.
- RAM utilizável e swap vêm de `MemTotal` e `SwapTotal` em `/proc/meminfo`, em unidades de 1024 bytes. Swap zero é válido. A RAM instalada permanece desconhecida. As demais leituras têm limite de 64 KiB por arquivo.
- Os demais coletores ficam ignorados. Listas vazias com enumeração desconhecida não comprovam ausência. O relatório descreve o ambiente atual, que pode ser virtualizado. A coleta não comprova saúde, desempenho ou compatibilidade.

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
