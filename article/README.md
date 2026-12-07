# Desenvolvimento do artigo científico

O manuscrito revisado se intitula *Experimental Modelling and Simulation-Based Comparison of PD, PI, PID, LQR, and LQI Controllers for DC Motor Speed Regulation*. A autoria no arquivo-fonte da revisão reúne Diogo Hantke Rodrigues Garcia, João Domingos Augusto dos Santos Pereira, Letícia Polatto de Novaes, Luiz dos Santos Menino e Wesley Matheus Basso, vinculados ao IFSP. A lista acadêmica no README identifica a equipe e o professor da disciplina.

| Parte do artigo | Trabalho que a sustenta |
| --- | --- |
| Título, autores, resumo, abstract e palavras-chave | Definem a aplicação do motor CC, a procedência da bancada e o escopo de simulação. Na revisão JME, o manuscrito e o resumo estão em inglês conforme a versão editorial localizada. |
| Introdução e trabalhos relacionados | Situam controle discreto, reguladores clássicos e quadráticos, aquisições amostradas e a comparação com as condições de bancada. |
| Materiais e métodos | Descrevem a montagem, os ensaios de varredura, a origem dos sinais e o ajuste da ondulação angular. |
| Modelagem e controle | Conectam as medições em regime, a estimativa de fase, a representação contínua/discreta e as leis de controle. |
| Resultados e discussão | Apresentam dados físicos em malha aberta, cenários simulados de degrau e perturbação periódica e limites dos sensores. A revisão explica o papel do pré-filtro no LQR. |
| Conclusão e referências | Discutem o compromisso entre rastreamento, saturação e rejeição e apontam a futura validação física dos controladores. |

## Evolução e acervo local

O acervo local `article/acervo-local/` reúne a versão inicial em inglês, arquivos preliminares, a revisão de **04/12/2026** com LaTeX, BibTeX, estilo, referências, figuras, tabelas e histórico editorial, e o documento técnico consolidado de **110 páginas**. A cópia de trabalho inclui o PDF revisado de nove páginas. A publicação desses arquivos foi condicionada à autorização dos autores. Por isso a cópia editorial fica em diretório ignorado pelo Git. O estado verificado é de revisão de manuscrito.

Para compilar o acervo local, selecione `Artigo_JME.tex` como documento principal na pasta `revisao-2026-12-04`. Na instalação LaTeX com as dependências do estilo, use pdfLaTeX, BibTeX e duas passagens de pdfLaTeX, conservando `figuras/`, `Referencias.bib`, `Opcoes_ABNT.bib` e `infocomp.sty`.

[Metodologia dos ensaios](../docs/ensaios.md) · [Resultados que sustentam o artigo](../results/README.md)
