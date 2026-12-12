# Stage 1 · Etapa 1

Local Linux checks on the foundation branch based on `c2692d2`.
Verificações locais em Linux na branch de fundação baseada em `c2692d2`.

| CPython | pytest | Wheel · scan |
| --- | --- | --- |
| 3.11.18 | 93 passed / passaram | OK |
| 3.12.14 | 93 passed / passaram | OK |
| 3.13.18 | 93 passed / passaram | OK |
| 3.14.10 | 93 passed / passaram | OK |
| 3.15.2 | 93 passed / passaram | OK |

Ruff 0.17.7 passed lint and formatting checks. Each isolated installation ran Portuguese help and a local scan outside the checkout. Python 3.10.22 returned 4 with bilingual guidance. Python 3.8 syntax was checked via AST. Synthetic trees, injected failures are separate from the unprivileged development scan. No user hardware or GitHub Actions runner was tested.

Ruff 0.17.7 aprovou as verificações de código e formatação. Cada instalação isolada executou a ajuda em português e uma coleta local fora do clone. Python 3.10.22 retornou 4 com orientação bilíngue. A sintaxe do Python 3.8 foi verificada via AST. Árvores sintéticas, falhas injetadas são distintos da coleta sem privilégios no ambiente de desenvolvimento. Não houve testes no hardware do mantenedor nem em um executor do GitHub Actions.

## Stage 2 · Etapa 2

Local checks on Linux before publication. Each wheel was installed without dependencies outside the checkout. The Python 3.10.22 launcher returned 4 with both languages. Ruff passed lint and formatting checks. The development scan ran without root. The Fedora and Motion trees are synthetic. The SMART tests use simulated responses and controlled Python subprocesses. No physical SMART query ran.

Verificações locais em Linux antes da publicação. O wheel foi instalado sem dependências fora do clone em cada ambiente. O launcher no Python 3.10.22 retornou 4 com orientação nos dois idiomas. O Ruff aprovou o código e a formatação. A coleta de desenvolvimento rodou sem root. As árvores do Fedora e do Motion são sintéticas. Os testes SMART usam respostas simuladas e subprocessos Python controlados. Nenhuma consulta SMART física foi executada.

| CPython | pytest | Wheel · scan |
| --- | --- | --- |
| 3.11.18 | 162 passed / passaram | OK |
| 3.12.14 | 162 passed / passaram | OK |
| 3.13.18 | 162 passed / passaram | OK |
| 3.14.10 | 162 passed / passaram | OK |
| 3.15.2 | 162 passed / passaram | OK |

## Stage 3 · Etapa 3

| CPython | pytest | Wheel · scan + assess (text / JSON) |
| --- | --- | --- |
| 3.11.18 | 306 passed / passaram | OK |
| 3.12.14 | 306 passed / passaram | OK |
| 3.13.18 | 306 passed / passaram | OK |
| 3.14.10 | 306 passed / passaram | OK |
| 3.15.2 | 306 passed / passaram | OK |

Local checks before publication included Ruff, isolated wheel installations and the Python 3.10.22 launcher (exit 4). The following assessments are simulations from synthetic Linux trees using a fixed evaluation date of 2026-12-11. They do not establish performance or hardware compatibility. No SMART device query ran.

As verificações locais antes da publicação incluíram Ruff, instalações isoladas do wheel e o launcher Python 3.10.22 (saída 4). As avaliações abaixo são simulações com árvores Linux sintéticas e data de avaliação fixa em 11/12/2026. Elas não comprovam desempenho nem compatibilidade de hardware. Nenhuma consulta SMART foi executada em dispositivo.

| Simulation / Simulação | light_desktop | light_server |
| --- | --- | --- |
| Fedora · Core i7-3770 · SATA | candidate | candidate |
| Positivo Motion · Atom x5-Z8350 · eMMC · Wi-Fi | limited | candidate |

In the Motion simulation, usable RAM falls between the desktop minimum and recommendation. eMMC A and B indicate 0–10% and 50–60% estimated consumption respectively. Pre-EOL is normal. Battery retention remains unknown because design capacity is missing.

Na simulação do Motion, a RAM utilizável está entre o mínimo e o recomendado para desktop. A e B do eMMC indicam consumo estimado de 0–10% e 50–60%, respectivamente. O pre-EOL é normal. A retenção da bateria permanece desconhecida por falta da capacidade de projeto.

## Terminal UX · Interface de terminal

Local Linux verification from the changes based on `aa82dcf`. Each of CPython 3.11.18, 3.12.14, 3.13.18, 3.14.10 and 3.15.2 passed 318 tests. Ruff lint and formatting passed. The isolated wheel ran help, scan, check, verbose output and assessment in text and JSON on all five versions. The Python 3.10 launcher returned 4. A PTY session exercised invalid input, check and exit. The Fedora and Motion scenarios are simulations. A separate venv installation ran the command outside the checkout. pipx refused metadata storage because this sandbox maps the root directory owner to nobody.

Verificação local em Linux sobre a base `aa82dcf`. Os 318 testes passaram em cada uma das cinco versões de CPython acima. Ruff aprovou a análise e a formatação. O pacote instalado em ambientes isolados executou ajuda, coleta, verificação, saída detalhada e avaliação em texto e JSON nas cinco versões. O lançador retornou 4 no Python 3.10. Em pseudoterminal foram testadas entrada inválida, verificação e saída. Fedora e Motion são simulações. Uma instalação separada via venv executou o comando fora do projeto. O pipx recusou a gravação de metadados porque neste ambiente o proprietário da raiz aparece como nobody.

## Stage 4 · Etapa 4

Historical verification at `21e9c4c`: 364 tests passed on each of the five Python versions above. Ruff passed. These results describe the earlier revision, not the current Linux-only scope.

Verificação histórica em `21e9c4c`: 364 testes passaram em cada uma das cinco versões de Python acima. Ruff aprovou. Esses resultados descrevem a revisão anterior, não o escopo atual exclusivo de GNU/Linux.

## Stage 5 · Etapa 5

Debian 12 i386 CPU and boot-media review on 2026-12-12, rechecked against the official sources below. Source verification: [Bookworm i386 supported hardware](https://www.debian.org/releases/bookworm/i386/ch02s01.en.html) §2.1.2.1 states: "Debian GNU/Linux bookworm will *not* run on 586 (Pentium) or earlier processors." That establishes i686 (Pentium Pro) as the minimum generation; only an unqualified "Pentium" with no later qualifier ranks as 586, while Pentium M, Pentium D and Athlon rank i686-or-newer. The same section notes a 64-bit CPU will probably want the amd64 installer instead of i386. [Bookworm installer requirements](https://www.debian.org/releases/bookworm/i386/ch03s04.en.html) §3.4 states: "The minimum values assumes that swap will be enabled and a non-liveCD image is used. The "No desktop" value assumes that the non-graphical (text-based) installer is used," and calls a Pentium 4 at 1 GHz the minimum *recommended* desktop system (a recommendation, not the absolute floor). The catalog records family 6 and generation i686 with the D12-cpu reference, `boot_media` non-Live plus swap, and the text installer without a desktop. A positive 32-bit decision requires explicit i686 capability or verified x86-64 support; an inferred CPU family or generation is informative only. Missing capability evidence, estimated-only evidence, an entry without `minimum_cpu`, or conflicting CPU signals (e.g. 64-bit capable with family 5) remain inconclusive; the Debian 13 profiles stay inconclusive (`catalog.debian13.*`) when the Debian 13 catalog entry is missing, and 32-bit UEFI stays inconclusive until the boot medium is verified. Synthetic tests cover i686 candidates, 586 and earlier exclusions, unknown, estimated and contradictory evidence, the missing-minimum and missing-Debian-13 fallbacks, boot media, and an end-to-end collected record with family 6 and no flags.

Schema compatibility and versioning: `cpu_family`, `cpu_generation` and `cpu_i686_capable` are new optional fields relative to the current main schema. Old `0.1` reports without them remain readable and valid in the new reader; absent capability evidence is assessed as inconclusive rather than eligible. Because the MachineReport schema sets `additionalProperties: false`, an older strict reader may reject a new report that includes these fields. The schema version stays `0.1` because the fields are optional additions and existing reports continue to validate; only the collector's population rule and the assessor's interpretation of missing/conflicting evidence are more conservative. Readers that previously inferred `cpu_i686_capable` from family alone now see it omitted (unknown) when flags lack affirmative evidence, and verified x86-64 CPUs still imply i686 capability.

Revisão de CPU e mídia de boot do Debian 12 i386 em 12/12/2026, reconferida nas fontes oficiais abaixo. Verificação de fontes: [hardware suportado do Bookworm i386](https://www.debian.org/releases/bookworm/i386/ch02s01.en.html) §2.1.2.1 afirma: "Debian GNU/Linux bookworm will *not* run on 586 (Pentium) or earlier processors" (o Debian GNU/Linux bookworm *não* funciona em processadores 586 (Pentium) ou anteriores). Isso estabelece i686 (Pentium Pro) como geração mínima; apenas "Pentium" sem qualificador posterior é classificado como 586, enquanto Pentium M, Pentium D e Athlon são i686 ou mais recentes. A mesma seção observa que uma CPU de 64 bits provavelmente deve usar o instalador amd64 em vez do i386. Os [requisitos do instalador Bookworm](https://www.debian.org/releases/bookworm/i386/ch03s04.en.html) §3.4 afirmam que os valores mínimos pressupõem swap habilitado e imagem não Live, e que o valor sem desktop pressupõe o instalador textual (não gráfico), além de chamar um Pentium 4 a 1 GHz de sistema mínimo *recomendado* para desktop (uma recomendação, não o piso absoluto). O catálogo registra família 6 e geração i686 com a referência D12-cpu, `boot_media` não Live mais swap, e instalador textual sem ambiente gráfico. Um veredito positivo de 32 bits exige capacidade i686 explícita ou suporte x86-64 verificado; a família ou a geração inferida é apenas informativa. Evidência de capacidade ausente, evidência apenas estimada, entrada sem `minimum_cpu`, ou sinais de CPU conflitantes (p. ex. capaz de 64 bits com família 5) permanecem inconclusivos; os perfis do Debian 13 seguem inconclusivos (`catalog.debian13.*`) quando a entrada do Debian 13 está ausente no catálogo, e UEFI de 32 bits segue inconclusivo até a mídia de boot ser verificada. Testes sintéticos cobrem candidatos i686, exclusões de 586 e anteriores, evidência desconhecida, estimada e conflitante, os fallbacks de mínimo ausente e de Debian 13 ausente, mídia de boot, e um registro coletado de ponta a ponta com família 6 e sem flags.

Compatibilidade de esquema e versioning: `cpu_family`, `cpu_generation` e `cpu_i686_capable` são novos campos opcionais em relação ao schema atual da main. Relatórios `0.1` antigos sem eles continuam legíveis e válidos no novo leitor; evidência de capacidade ausente é avaliada como inconclusiva, nunca elegível. Como o schema MachineReport usa `additionalProperties: false`, um leitor estrito antigo pode rejeitar um relatório novo que inclua esses campos. A versão do schema permanece `0.1` porque os campos são adições opcionais e os relatórios existentes continuam válidos; apenas a regra de preenchimento do coletor e a interpretação do avaliador para evidência ausente/conflitante se tornaram mais conservadoras. Leitores que antes inferiam `cpu_i686_capable` a partir da família agora veem o campo omitido (desconhecido) quando as flags não trazem evidência afirmativa, e CPUs x86-64 verificadas seguem implicando capacidade i686.

Actual local results on 2026-12-12 (`timeout 120 python3 -m pytest tests/test_assess.py tests/test_scan.py -q` → 207 passed; `timeout 120 python3 -m pytest tests/ -q` → 461 passed; Ruff 0.17.7 check and format passed). Resultados locais reais em 12/12/2026 (alvo: 207 passaram; suíte completa: 461 passaram; Ruff 0.17.7 aprovou lint e formato).

| CPython | pytest | Ruff |
| --- | --- | --- |
| 3.11.6 | 461 passed / passaram | lint and format passed / aprovados |

## Physical verification · Verificação física

Fedora 45 (Core i7-3770): installation via pipx, local collection and assessment, compact and detailed views. Debian 13 (Positivo Motion): local collection, eMMC observations, assessment, saving and reopening by number. Active SMART queries remain unvalidated and disabled. The manual questionnaire on GNU/Linux still requires physical verification.

Fedora 45 (Core i7-3770): instalação via pipx, coleta e avaliação locais, resumo e detalhes. Debian 13 (Positivo Motion): coleta local, observações de eMMC, avaliação, gravação e reabertura por número. Consultas SMART ativas continuam sem validação e desabilitadas. O questionário manual em GNU/Linux ainda requer validação física.
