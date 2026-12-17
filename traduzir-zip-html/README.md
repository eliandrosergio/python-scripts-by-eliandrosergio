# traduzir-zip-html

Traduz um site estático (arquivos HTML dentro de um `.zip`) de um idioma para outro e gera um novo `.zip` com o conteúdo traduzido, mantendo a estrutura original.

## O que faz

- Pergunta interativamente o nome do ZIP, o idioma original e o idioma de destino (apenas siglas: `en`, `pt`, `fr`, etc.).
- Traduz o texto visível das páginas, além dos atributos `title` e `alt`.
- Traduz apenas os **comentários** dentro de blocos de código (`<pre>`), deixando o código em si intacto. Tags como `<code>`, `<script>` e `<style>` são ignoradas.
- Atualiza o atributo `lang` da tag `<html>` para o idioma de destino.
- Copia sem alteração todos os outros arquivos do ZIP (CSS, JS, imagens, etc.).
- Agrupa vários trechos por requisição para acelerar e usa um cache em disco, então dá para interromper (`Ctrl+C`) e continuar depois sem perder o que já foi traduzido.
- Usa o Google Translate (endpoint `gtx`) e, se o seu IP estiver bloqueado, troca automaticamente para o MyMemory.

## Dependências

- Python 3.9+
- Bibliotecas: `requests`, `beautifulsoup4`, `lxml`, `tqdm`

```bash
pip install requests beautifulsoup4 lxml tqdm
```

## Uso

```bash
python3 traduzir_zip_html.py
```

Exemplo de sessão:

```text
=== Tradutor de ZIP com HTML ===

Nome do arquivo ZIP (ex.: meu_site.zip): textual.textualize.io.zip

Idioma ORIGINAL dos conteúdos:
  Use apenas a sigla. Exemplos: en (inglês), pt (português), es (espanhol), ...
  Digite '?' para ver todas as siglas disponíveis.
  Sigla: en

Idioma PARA O QUAL deseja traduzir:
  Sigla: pt

Entrada : textual.textualize.io.zip
Idiomas : en (inglês) -> pt (português)
Saída   : textual.textualize.io_pt.zip
```

O arquivo de saída recebe o nome do ZIP original, seguido de `_` e da sigla do idioma de destino:

```text
textual.textualize.io.zip  (en -> pt)  =>  textual.textualize.io_pt.zip
meu_site.zip               (pt -> fr)  =>  meu_site_fr.zip
```

Se o arquivo de saída já existir, o script pede confirmação antes de sobrescrever.

## Idiomas suportados

Digite `?` no prompt para ver a lista completa. As siglas aceitas são:

`af`, `ar`, `bg`, `bn`, `ca`, `cs`, `da`, `de`, `el`, `en`, `es`, `et`, `fa`, `fi`, `fr`, `he`, `hi`, `hr`, `hu`, `id`, `it`, `ja`, `ko`, `lt`, `lv`, `nl`, `no`, `pl`, `pt`, `ro`, `ru`, `sk`, `sl`, `sr`, `sv`, `sw`, `th`, `tr`, `uk`, `vi`, `zh-CN`, `zh-TW`

## Cache

As traduções ficam salvas na pasta onde o script é executado, em um arquivo por par de idiomas:

```text
traducao_cache_<origem>_<destino>.json   # ex.: traducao_cache_en_pt.json
```

- Rodar de novo o mesmo par de idiomas reaproveita tudo o que já foi traduzido.
- Trechos que falharam por erro de rede **não** são gravados no cache; o script avisa quantos foram e basta executar outra vez para tentar só esses.
- Apague o arquivo de cache para forçar uma tradução do zero.

## Dica: combinar com o `salvar-site`

O [`salvar-site`](../salvar-site/) baixa um site para uma pasta. Para traduzi-lo, compacte a pasta e use este script:

```bash
zip -r site.zip pasta_do_site/
python3 traduzir_zip_html.py
```

## Observações

- A tradução é automática: revise os trechos importantes, principalmente termos técnicos, que podem ser traduzidos de forma literal.
- O endpoint `gtx` do Google não é uma API oficial e pode ser limitado ou bloqueado; o fallback MyMemory tem limite diário gratuito e é mais lento.
- Só arquivos `.html` e `.htm` são traduzidos. Textos que vêm de JavaScript (conteúdo carregado dinamicamente, índices de busca, etc.) não são alterados.
- O script faz pausas entre as requisições para não sobrecarregar os serviços de tradução, então sites grandes podem levar bastante tempo na primeira execução.
