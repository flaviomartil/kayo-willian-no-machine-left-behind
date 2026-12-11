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

Ruff 0.17.7 passed lint and formatting checks. Each isolated installation ran Portuguese help and a local scan outside the checkout. Python 3.10.22 returned 4 with bilingual guidance. Python 3.8 syntax was checked via AST. Synthetic trees, injected failures and simulated Android signals are separate from the unprivileged development scan. No user hardware or GitHub Actions runner was tested.

Ruff 0.17.7 aprovou as verificações de código e formatação. Cada instalação isolada executou a ajuda em português e uma coleta local fora do clone. Python 3.10.22 retornou 4 com orientação bilíngue. A sintaxe do Python 3.8 foi verificada via AST. Árvores sintéticas, falhas injetadas e sinais simulados de Android são distintos da coleta sem privilégios no ambiente de desenvolvimento. Não houve testes no hardware do mantenedor nem em um executor do GitHub Actions.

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

Local Linux verification based on `264d096`. CPython 3.11.18, 3.12.14, 3.13.18, 3.14.10 and 3.15.2 each passed 364 tests. Ruff checks passed. In each isolated wheel installation, manual output with unknown answers was assessed in a simulated Termux environment, alongside Linux scan, check and assessment checks. Python 3.10 returned 4. A PTY on Linux with TERMUX_VERSION set exercised the Portuguese questionnaire, correction, save, immediate assessment and reopening by number. No physical Android device or transfer was tested.

Verificação local em Linux sobre a base `264d096`. Cada uma das cinco versões acima passou nos 364 testes. Ruff aprovou análise e formatação. Cada instalação isolada do pacote gerou e avaliou um relatório manual com respostas desconhecidas em Termux simulado, além dos testes de coleta, verificação e avaliação em Linux. Python 3.10 retornou 4. Em pseudoterminal Linux com TERMUX_VERSION definido, foram testados o questionário em português, correção, gravação, avaliação imediata e reabertura por número. Nenhum aparelho Android físico ou transferência real foi testado.
