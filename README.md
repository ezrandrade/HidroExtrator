# HidroExtrator

![HidroExtrator](hidroextrator/icon.png)

**QGIS plugin for DEM-based stream networks, drainage basins and modeled headwaters.** Select a digital elevation model and export three linked vector layers to a single GeoPackage. Headwaters represent modeled channel starts. The user interface is in Brazilian Portuguese.

O HidroExtrator extrai bacias, rede hidrográfica e pontos iniciais dos canais. A opção de suavização mantém as divisas compartilhadas e os nós da rede.

## Instalação e uso

1. Obtenha o pacote instalável da versão em Releases. No QGIS, abra **Complementos → Gerenciar e instalar complementos → Instalar a partir de ZIP** e selecione o arquivo.
2. Abra **Complementos → HidroExtrator**. Selecione um MDE com SRC definido e indique a pasta de saída.
3. Use **Calcular limiares deste MDE** para consultar a resolução e os valores mínimo, automático e máximo. Clique em **Extrair rede, bacias e nascentes**.
4. Use o campo compartilhado `bacia_id` para relacionar os resultados. A camada de nascentes também registra o identificador do trecho de origem.

Em grades de 30 × 30 m ou 1″ × 1″ o padrão é 500 células, limitado ao maior valor que gera um trecho. Outras grades usam Otsu sobre o logaritmo da acumulação D8. O limiar pode ser ajustado manualmente. Recortes do MDE podem truncar bacias. A posição das cabeceiras estimadas requer verificação para uso como inventário de nascentes.

## Compatibilidade

Versão experimental. Alvo declarado a partir do QGIS 3.44 na série 3 e QGIS 4.x, incluindo 4.2.x. Requer NumPy e os bindings Python do GDAL/OGR. Ensaios locais em Linux com QGIS 3.40.6. A homologação direta nas séries-alvo permanece pendente.

## Documentação e licença

[Manual em português](hidroextrator/LEIA-ME.md) · [MDE de demonstração](hidroextrator/demonstracao/dois_vales_30m.tif) · [Licença GPL-3.0-or-later](LICENSE)

Manutenção: Esdras de Lima Andrade. Para relatar um problema, abra uma issue com as versões do QGIS e do plugin, o sistema operacional, a resolução do MDE, o limiar e a mensagem de erro.
