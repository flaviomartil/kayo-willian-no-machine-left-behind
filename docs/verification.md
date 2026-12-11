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
