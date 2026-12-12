# Avaliar um relatório salvo

[English](../en/assess.md) · [Coletar um relatório](scan.md)

Use Python 3.11 ou superior. Na raiz do clone, execute um dos comandos abaixo. Com o pacote instalado, substitua `python -B -m nmlb` por `nmlb`.

```sh
python -B -m nmlb --lang pt-BR assess machine.json
python -B -m nmlb --lang pt-BR assess machine.json --format text -o assessment.txt
python -B -m nmlb assess machine.json --format json -o assessment.json
python -B -m nmlb --lang pt-BR assess - < machine.json
```

O comando avalia a máquina descrita no arquivo, mesmo em outro computador. Ele não executa coleta, consultas SMART nem conexões externas. O texto vai para stdout por padrão. Use `-` para stdin ou stdout. A seleção de idioma segue o [scan](scan.md). O JSON usa identificadores estáveis em inglês, chaves de mensagem e parâmetros. A saída textual traduz essas chaves.

## Verificação direta ou relatório salvo

`nmlb check` coleta uma vez e avalia o resultado em memória. Só grava um relatório se receber `-o CAMINHO`. Como a coleta, retorna 6 se nenhum dado de hardware for detectado. `nmlb assess machine.json` lê apenas o inventário salvo. Ambos usam as mesmas regras.

O resumo mostra a capacidade de até três discos e informa quantos outros existem. As unidades binárias arredondadas representam capacidade total. O espaço livre precisa ser verificado à parte. Candidatos ativos incluem exemplos de uso. Modos com recursos insuficientes aparecem com limitações. As entradas de pesquisa ficam na visão técnica. Use `--verbose` para ver limites, evidências, somas de verificação, fontes e referências de pesquisa. Use `--format json` para obter o AssessmentReport completo com valores exatos das evidências. Para guardar todo o inventário, salve-o separadamente com `nmlb scan -o machine.json`.

## Como ler o veredito

Leia primeiro os achados críticos. Depois confira o disco alvo, as evidências, os requisitos de instalação e as pendências. Ambos os perfis usam o instalador Debian 13 amd64 como referência. Mesmo um candidato exige verificação de espaço livre, swap, mídia de boot, suporte ao hardware, serviço de rede e carga real. A ferramenta não garante desempenho, confiabilidade, segurança física ou compatibilidade.

| Perfil | Modo | RAM mínima | RAM recomendada | Capacidade bruta de um disco |
| --- | --- | ---: | ---: | ---: |
| `light_desktop` | Com ambiente gráfico | 1 GB | 2 GB | 10 GB |
| `light_server` | Sem ambiente gráfico | 512 MB | 1 GB | 4 GB |

Os [requisitos do instalador Debian](https://www.debian.org/releases/trixie/amd64/ch03s04.en.html) pressupõem swap e mídia de instalação não Live. O modo sem ambiente gráfico pressupõe o instalador textual. O NMLB compara bytes sem arredondar e adota a convenção local de 2^20 bytes por MB e 2^30 por GB. Essas conversões são escolhas do projeto. Não há margem extra de desempenho.

1. `not_recommended` aplica-se à imagem em uma CPU incompatível ou ao disco selecionado com falha SMART explícita. Faça backup dos dados importantes e avalie outros discos separadamente. Esse risco tem prioridade sobre medições ausentes.
2. `not_evaluable` indica falta de um dado obrigatório ou de referência atual. UEFI de 32 bits exige verificação específica do carregador de boot. Firmware desconhecido deixa uma verificação pendente. Um processo Python de 32 bits sozinho não exclui uma CPU de 64 bits.
3. `limited` indica limitação conhecida de disco ou memória, inclusive RAM entre o mínimo e o recomendado.
4. `candidate` indica capacidade inicial suficiente na comparação documentada. Um servidor com apenas Wi-Fi segue elegível. Confira vínculo de driver, conexão e carga separadamente.

A RAM utilizável tem prioridade. Abaixo do mínimo, uma quantidade instalada desconhecida ou suficiente deixa a comparação inconclusiva. Se ambas estiverem abaixo do mínimo, há limitação. A RAM instalada sozinha permite comparação nominal. RAM utilizável acima da instalada exige conferir as duas medições.

O alvo é o maior dispositivo físico elegível, não removível e de tamanho conhecido. O menor ID local em ordem alfabética desempata. Os tamanhos nunca são somados. Em coletas automáticas e [relatórios manuais](manual.md), a comparação exige evidência de interface ATA nativa, NVMe, MMC ou SD. Discos com sinais de virtualização ou origem incerta não comprovam capacidade. Inventário incompleto, tamanho ou removibilidade desconhecidos impedem uma conclusão negativa quando podem mudar o resultado. Um disco suficiente já confirmado pode qualificar o perfil. Os IDs locais valem apenas para a entrada analisada.

## Saúde e incerteza

- Os indicadores eMMC A e B são independentes. Os códigos 0x01 a 0x0A indicam consumo estimado entre (código − 1) × 10% e código × 10%. O código 0x0B ultrapassa a vida máxima estimada. Pre-EOL 0x01 indica normal, 0x02 alerta e 0x03 urgência. Os demais valores, inclusive zero, ficam sem interpretação. Alertas pedem backup. Nenhum código prevê a data de falha.
- Uma falha SMART registrada com origem smartctl é crítica. Contagens ATA de setores realocados ou pendentes exigem contexto do fabricante. Sem leitura de saúde, o disco não pode ser considerado saudável. As consultas SMART ativas seguem desabilitadas até a validação física.
- A retenção de bateria exige unidades coerentes e capacidades plena e de projeto válidas. Sem capacidade de projeto, o percentual fica desconhecido. Retenção não comprova segurança elétrica. Um driver ausente no kernel observado pode existir em outro.

## Catálogo e rastreabilidade

O [catálogo](../../nmlb/rules/distributions.json) e as [referências](../../nmlb/rules/references.json) usam a data de verificação de 11/12/2026 registrada no Rascunho 3 da especificação técnica. Debian 13 amd64 e Debian 12 i386 estão ativos. Os [requisitos de hardware do Bookworm i386](https://www.debian.org/releases/bookworm/i386/ch02s01.en.html) informam que o Debian 12 não funciona em processadores 586 (Pentium) ou anteriores, portanto a geração mínima suportada é i686 (Pentium Pro ou mais recente). Os [requisitos do instalador Bookworm](https://www.debian.org/releases/bookworm/i386/ch03s04.en.html) recomendam Pentium 4 a 1 GHz para desktop e informam 1 GB mínimo, 2 GB recomendado e 10 GB de disco com ambiente gráfico, e 256 MB mínimo, 512 MB recomendado e 4 GB de disco sem ambiente gráfico. Os dois modos pressupõem swap e mídia de instalação não Live; o modo sem ambiente gráfico pressupõe o instalador textual. Uma CPU x86 de 64 bits supera o mínimo i686. Uma CPU x86 de 32 bits só é candidata quando a família ou a geração da CPU comprova suporte a i686; caso contrário, a elegibilidade permanece inconclusiva. A [cobertura LTS do Debian 12](https://www.debian.org/News/2026/20260712) inclui i386 até 30/06/2028, limitada a algumas arquiteturas e pacotes. Uma CPU não x86 é desaconselhada para ambas as imagens. UEFI de 32 bits permanece inconclusivo para as duas imagens até a mídia de boot específica ser verificada.

antiX 26.1, Void Linux i686 e MX Linux 25 permanecem entradas de pesquisa e ficam inconclusivos. O [FAQ do antiX](https://robin-antix.codeberg.page/antiX-FAQ/antiX26/) informa valores a partir de 256 MB mais swap para o antiX-core e mínimo recomendado de 512 MB, mas nenhuma data de fim de suporte foi encontrada. O [manual do Void Linux](https://docs.voidlinux.org/installation/index.html) exige Pentium 4 com SSE2 para i686, o que os dados coletados não conseguem confirmar, e não informa valores recomendados para desktop. O [manual do MX 25](https://raw.githubusercontent.com/MX-Linux/mx-docs/master/mxum_en.pdf) é somente 64 bits e informa espaço livre em vez de capacidade bruta do disco, sem data de fim de suporte do MX encontrada.

O avaliador usa sua própria data UTC. Exatamente 180 dias após a verificação ainda estão dentro do prazo. Uma referência mais antiga ou com fim de suporte atingido está vencida. Um relógio anterior à atualização das regras ou à verificação da entrada não é confiável. Confira UTC por outro meio e consulte as fontes oficiais. Uma data muito futura pode parecer um catálogo antigo. Não há atualizações automáticas.

O [esquema AssessmentReport 0.1](../../schemas/assessment-0.1.schema.json) registra o SHA-256 dos bytes exatos da entrada. Isso correlaciona relatórios sem autenticá-los. Cada caminho de evidência usa o ID local do item entre colchetes. `missing_facts` lista impedimentos e `checks` lista verificações operacionais. Revise os relatórios antes de compartilhá-los.

## Arquivos e códigos de saída

Use um arquivo regular MachineReport 0.1 em UTF-8 de até 2 MiB. Entrada inválida ou incompatível retorna 3. Uma avaliação válida, mesmo inconclusiva, retorna 0. Erro de uso retorna 2, saída insegura 5 e interrupção 130. Aplicam-se as [regras de gravação segura](scan.md#como-salvar-com-segurança). Com `--force`, somente uma avaliação anterior do mesmo formato pode ser substituída. O texto detalhado inclui uma soma de verificação para detectar edições. O resumo guarda essa soma em um atributo estendido do arquivo. Se o sistema de arquivos não oferecer esse recurso ou uma cópia perder o atributo, use um novo nome porque a substituição será recusada. Mantenha entrada e saída separadas. O redirecionamento pelo shell fica fora dessas proteções.
