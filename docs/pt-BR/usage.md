# Instalação e uso

[Voltar ao README](../../README.pt-BR.md) · [English](../../README.md)

Descubra se um computador Linux antigo pode servir como desktop leve ou servidor. O NMLB funciona offline como usuário comum. Ele lê informações do hardware e compara os dados com requisitos documentados de instalação. Nenhuma distribuição é instalada.

## Instale para seu usuário

Use Linux, Python 3.11 ou superior e o `pipx` da sua distribuição. Em uma cópia confiável deste repositório, abra o terminal na pasta que contém `pyproject.toml` e execute sem sudo.

```sh
pipx install .
```

O pipx cria um ambiente isolado. Se ele avisar que a pasta dos comandos está fora do PATH, execute `pipx ensurepath` e reabra o terminal. A instalação pode baixar ferramentas de compilação. O NMLB usa apenas a biblioteca padrão do Python em execução. Para experimentar sem instalar, use `python3 -B -m nmlb` na pasta do projeto.

### Alternativa com o venv do Python

Se o pipx estiver indisponível ou recusar a pasta de instalação, crie um ambiente privado novo na pasta do projeto. O comando fica disponível em qualquer pasta do terminal ativo. Em um novo terminal, repita a última linha a partir da pasta do projeto.

```sh
python3 -m venv .venv
.venv/bin/python -m pip install .
. .venv/bin/activate
```

## Primeira verificação

Execute `nmlb`, digite **1** e pressione **Enter**. O resumo mostra processador, memória, armazenamento, possíveis usos, opções de Linux e pontos de atenção. Uma opção candidata é uma estimativa inicial. Confira a saúde do disco, o espaço livre e a compatibilidade do hardware antes de instalar.

- **2** abre o [questionário manual](manual.md). Pressione Enter quando não souber a resposta. Revise e escolha salvar ou salvar e avaliar.
- **3** salva um relatório de hardware com um apelido opcional para o computador.
- **4** mostra a pasta da biblioteca e abre um relatório pelo número, com apelido separado de fabricante/modelo e data legível. Pressione **I** para importar um arquivo externo; caminho inválido permite tentar de novo sem sair da tela.
- **5** altera o idioma durante a sessão.
- **6** sai do menu. Ctrl+D em uma linha vazia do menu encerra o programa e Ctrl+C interrompe a operação.

Os relatórios de hardware ficam na pasta Documentos configurada, em `NMLB/reports`. Se ela estiver indisponível, o destino será `~/NMLB/reports`. Revise os relatórios antes de compartilhar.

Para consultar as opções de um comando sem executá-lo, use `--help`. Por exemplo, `nmlb --lang pt-BR scan --help` mostra as opções de coleta em português.

Se a entrada ou a saída estiver redirecionada, `nmlb` sozinho exibe a ajuda. Para uma verificação direta sem salvar relatórios, use `nmlb check`.

```sh
nmlb --lang pt-BR check
nmlb check --verbose
nmlb --no-color check
nmlb scan -o machine.json
nmlb assess machine.json
nmlb check --format json
```

Use `--lang en` antes do comando para escolher inglês. Cada alerta tem uma identificação em texto. Defina `NO_COLOR` ou use `--no-color` para desativar as cores do terminal. Arquivos, saídas redirecionadas e JSON sempre saem sem cores.

[Coleta e gravação segura](scan.md) · [Avaliação, limites e detalhes técnicos](assess.md)
