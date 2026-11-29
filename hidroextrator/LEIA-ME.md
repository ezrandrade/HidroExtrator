# HidroExtrator 0.4.7

Em Complementos → Gerenciar e instalar complementos → Instalar a partir de ZIP, selecione o ZIP inteiro. Abra Complementos → HidroExtrator → HidroExtrator. Escolha um raster do projeto ou procure um arquivo em disco. A primeira banda deve representar elevações, com SRC, transformação espacial e NoData corretamente definidos.

Clique em **Extrair rede, bacias e nascentes**. Cada execução cria uma subpasta exclusiva com hidrografia.gpkg. Escolha uma pasta para conservar os arquivos. Com o campo vazio, os resultados ficam no diretório temporário do sistema. As camadas são adicionadas ao projeto quando a tarefa termina.

Use **Calcular limiares deste MDE** para consultar a resolução do MDE (largura × altura da célula, em metros para SRC projetado ou graus para SRC geográfico), o mínimo (1 célula), o automático e o máximo que ainda produz um trecho. A consulta é opcional e não grava camadas. A extração também informa esses valores.

## Interpretação

O preenchimento de depressões usa Priority-Flood. O escoamento segue o maior declive entre oito vizinhos (D8). Nos planos, o caminho de descoberta da inundação resolve os empates e permite o escoamento. Bordas e células adjacentes a NoData podem atuar como saídas. O preenchimento também afeta depressões naturais. Em áreas planas, canais e divisores são sensíveis ao desempate e à resolução do MDE.

A acumulação inclui a própria célula. Para grades projetadas de 30 × 30 m (tolerância de 1 mm por dimensão), o modo automático usa 500 células, equivalentes a 45 ha. O padrão de 500 células também se aplica a grades geográficas de 1″ × 1″ (1/3.600 de grau em ambas as dimensões, com tolerância de 0,00000001 grau). Nesse caso a área em hectares varia com a latitude. Se o máximo que gera um trecho for menor que 500, aplica esse máximo. Para as demais resoluções, o modo automático estima um limiar por MDE pela separação de Otsu do logaritmo da acumulação D8 em duas classes. Cada célula válida tem o mesmo peso. O limiar é a menor acumulação observada na classe superior, limitada à maior acumulação que tem receptor a jusante para permitir um trecho linear. O cálculo usa apenas o relevo e produz uma estimativa exploratória. Pode incluir trajetos de vertente, sobretudo em encostas regulares, planícies ou áreas artificialmente drenadas. Compare com uma base hidrográfica de referência na escala desejada. A opção manual aceita um limiar em células. Para comparar áreas ou datas, escolha um limiar coerente com a resolução e com a escala dos canais de interesse. Por exemplo, 1.000 células de 30 × 30 m representam 0,90 km².

* **rede_drenagem** contém linhas orientadas de montante para jusante, segmentadas nas confluências, com trecho_id, bacia_id, acum_ini, acum_fim e limiar_cel.
* **nascentes** contém um ponto no início de cada canal sem afluente a montante na rede extraída. Confluências, cruzamentos e demais vértices intermediários não geram pontos. Os atributos nascente_id, trecho_id e bacia_id identificam o ponto, seu trecho e sua bacia. acum_cel e limiar_cel registram a acumulação local e o limiar aplicado. A posição representa uma cabeceira estimada pelo MDE e depende do limiar. A identificação de surgências naturais requer verificação de campo.
* **bacias** contém um multipolígono por exutório com rede extraída, com bacia_id, n_celulas (área contribuinte em células) e limiar_cel. Áreas que escoam para saídas sem trecho linear ficam fora da camada. O campo bacia_id relaciona os trechos e a bacia da mesma execução.

O processamento preserva a grade e o SRC. Em grade geográfica sem rotação, as distâncias entre centros são aproximadas por linha usando o elipsoide do SRC. Para análises com limiar em área física, prefira grade projetada adequada à área de estudo. Recortes do MDE podem truncar bacias e a contribuição de montante. A rede representa caminhos potenciais de escoamento superficial e requer comparação com hidrografia de referência para uso cartográfico.

## Ambiente

Plugin Python com NumPy e GDAL/OGR do QGIS. Processa a grade em memória, em tarefa de segundo plano. Tempo e consumo de RAM aumentam com o número de células. Alvo declarado: QGIS 3.44.x e QGIS 4.x, inclusive 4.2.x. Ensaio funcional local em QGIS 3.40.6/Linux com MDEs sintéticos, incluindo relevo com duas bacias, depressão, NoData e coordenadas geográficas. A validação nas versões-alvo e em MDEs reais está pendente.

## Suavização topológica (0.2.0)

A opção **Suavizar divisas e canais preservando a topologia** vem ativada. Desmarque-a para obter a vetorização da grade D8 e comparar as geometrias.

Nas divisas, o algoritmo substitui cada canto elegível por um chanfro curto, com recuo de um quarto de célula em cada lado. As bacias consultam os mesmos rótulos da grade e produzem os mesmos vértices na aresta comum. Encontros de três ou mais regiões, contatos diagonais, bordas do MDE e contatos com NoData permanecem fixos. O contorno junto a células válidas sem bacia extraída também pode ser arredondado. As áreas geométricas individuais podem variar ligeiramente. O atributo n_celulas mantém a contribuição hidrológica calculada no raster original.

Nos canais, a suavização arredonda mudanças de direção e fixa os extremos de cada trecho, inclusive nascentes, confluências e exutórios. A alteração local mantém o segmento intermediário de cada conexão entre centros de células. O plugin verifica a validade de cada bacia e a inclusão do trecho suavizado em sua bacia. Se a inclusão falhar, o plugin insere os cantos exatos da grade nas travessias diagonais do trecho e testa novamente. Se necessário, testa o traçado sem suavização com os mesmos cantos fixos. Uma inconsistência persistente interrompe a gravação.

Teste complementar em Linux: três bacias sintéticas com divisa escalonada, ponto triplo, enclave e vazio NoData. A união das bacias coincidiu com a cobertura original e as interseções entre bacias tiveram área zero. Três trechos ligados a uma confluência mantiveram seus extremos e interseções.
