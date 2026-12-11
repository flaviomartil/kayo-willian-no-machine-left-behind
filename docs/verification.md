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
