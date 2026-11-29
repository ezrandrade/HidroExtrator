# Verificação local do HidroExtrator 0.4.7

Data: 28 de novembro de 2026. Artefato avaliado: HidroExtrator_0.4.7.zip (107685 bytes).

SHA-256: `1d0204285188b659876871629dd81246f7b8313eaea48be292f9fd442d4021d9`

As ferramentas foram executadas sobre o conteúdo extraído do ZIP de distribuição. Os resultados descrevem essa versão. A infraestrutura do QGIS executa a própria análise após a submissão.

| Verificação | Resultado |
|---|---|
| Bandit 1.9.4 | 0 achados, 0 erros de análise |
| detect-secrets 1.5.0 | 0 candidatos, todos os arquivos incluídos na enumeração, verificações locais |
| Flake8 7.5.0 | 79 avisos de estilo. E501: 57, E231: 20, E306: 2 |
| ZIP | CRC íntegro, raiz única, 11 arquivos regulares, nomes únicos, sem componentes de caminho ocultos ou ascendentes |
| Permissões e arquivos | Nenhum executável, link simbólico, bytecode ou binário compilado. Os recursos gráficos e o GeoTIFF sintético integram a distribuição |
| Configuração | Nenhuma configuração de supressão de scanner embutida |
| Integração | QGIS 3.40.6/Linux. Ícone da ação renderizado a 24 px, diálogo, tarefa, gravação e abertura das três camadas. Ensaios com dados sintéticos, grade de 1″ e teste de divisas |

## Reprodução

Extraia o ZIP em uma pasta vazia e execute estes comandos a partir da pasta que contém hidroextrator. O arquivo flake8.txt inclui os avisos individuais. O código de saída de Flake8 reflete os avisos.

```sh
bandit -r hidroextrator -f json -o bandit.json
detect-secrets scan --all-files --no-verify hidroextrator > detect-secrets.json
flake8 --isolated hidroextrator > flake8.txt
```

A opção de detect-secrets mantém a deteção local e evita consultar serviços externos para verificar credenciais. Os ensaios cobrem o código distribuído e seu empacotamento. A homologação direta em QGIS 3.44.x e 4.2.x e o parecer do repositório estão pendentes.

[Critérios de publicação](https://plugins.qgis.org/docs/publish) · [Varredura de segurança](https://plugins.qgis.org/docs/security-scanning) · [Ferramentas oficiais](https://plugins.qgis.org/docs/security-scanning/tools)
