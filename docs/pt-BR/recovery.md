# Procedimentos de recuperação

[English](../en/recovery.md) · [Coleta de hardware](scan.md) · [Entrada manual](manual.md) · [Avaliação](assess.md)

O NMLB inspeciona um computador e registra o que encontra. Não repara hardware, recupera arquivos, verifica ou repara sistemas de arquivos, apaga discos, particiona discos, restaura backups nem instala sistema operacional. Inspeção, reparo e instalação são decisões separadas, cada uma com suas verificações. As regras detalhadas de cada passo estão em [Coleta de hardware](scan.md), [Entrada manual](manual.md) e [Avaliação](assess.md). Os comandos do NMLB apenas inspecionam e relatam; não reparam nem instalam. Inicializar um sistema live para executá-los é um passo separado e pode gravar nos discos (veja o cuidado abaixo).

## Fluxo de recuperação

1. **Proteja os dados.** Faça backup dos arquivos importantes em armazenamento separado e conhecido como bom; verifique os backups antes de mexer em qualquer coisa.
2. **Prepare uma mídia live verificada.** Obtenha uma imagem GNU/Linux confiável da fonte oficial e verifique-a contra checksums ou assinatura; grave-a em um pendrive descartável, confirme o dispositivo alvo e inicialize o alvo em **Try / Live**, não **Install**.
3. **Inspecione.** Inicialize a sessão live ou use um ambiente Linux instalado adequado; execute, por exemplo, `nmlb check` — da cópia confiável `python3 -B -m nmlb check`, ou o `nmlb check` instalado — e leia o resultado com [Coleta de hardware](scan.md) e [Avaliação](assess.md).
4. **Use a entrada manual se necessário.** Se o alvo não puder executar o NMLB, não inicializar ou não tiver um pendrive live adequado, use `nmlb manual` (escolha **2** no menu) num computador Linux adequado, respondendo sobre o alvo; os fatos são declarações suas, não hardware verificado. Veja [Entrada manual](manual.md).
5. **Decida sobre reparo ou instalação separados.** Leia achados críticos, fatos inconclusivos e verificações operacionais; identifique o que realmente falhou. Um resultado de inspeção não é, por si só, reparo nem instalação. Repare ou instale só depois de backups, mídia verificada, alvo confirmado e plano claro. Faça nova coleta depois e verifique os dados.

Inicializar uma sessão live não é, por si só, uma sessão somente leitura: montagens automáticas ou outra atividade do SO no ambiente live podem gravar no disco do alvo. Não assuma que uma sessão live deixa os discos do alvo inalterados.

## Cuidados com a mídia live

- Verifique a imagem contra checksums ou assinatura publicados pela distribuição; não confie em checksums servidos pelo mesmo download.
- Gravar a imagem apaga o pendrive; confirme que ele não contém dados a preservar.
- Inicialize **Try / Live**, não **Install**; não execute instalador, formatador de disco ou modo de recuperação que grave só para testar o NMLB.
- Mantenha backups e pendrive live separados. Sessões live costumam ser temporárias; copie relatórios salvos ou dados recuperados antes de encerrar.
- Confirme quais discos montados contêm a única cópia antes de executar qualquer coisa que grave.

## Cuidados com disco com falha

- Achados de disco como `disk_failure`, `smart_failed`, `pending_sectors`, `reallocated_sectors`, `urgent`, `exceeded`, `not_recommended` e alertas de saúde são sinais, não prova de que um disco está morto ou seguro.
- Não grave, formate, restaure por cima nem execute recuperação invasiva em disco suspeito enquanto ele possa conter a única cópia; primeiro, quando for seguro, copie dados legíveis para armazenamento conhecido como bom, sem religar ou tentar repetidamente o disco suspeito.
- Uma falha física reportada de disco significa parar de depender dessa unidade e considerar substituto conhecido como bom ou recuperação profissional; mantenha o disco como está, a menos que um plano de recuperação verificado mude isso.

## Comandos de inspeção

```sh
nmlb check
nmlb scan -o machine.json
nmlb assess machine.json
nmlb manual -o machine.json
```

Na raiz do clone confiável, substitua `nmlb` por `python3 -B -m nmlb`.

