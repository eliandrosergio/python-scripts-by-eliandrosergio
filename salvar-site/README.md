# salvar-site

Baixa um site (ou uma seção dele) para leitura offline usando `wget` e gera automaticamente um `indice.html` com as páginas na ordem do menu do site.

## O que faz

- Faz o espelhamento local com `wget` (`-m -np -p -k -E`), reescrevendo links para funcionar offline.
- Detecta a página "hub" (a que tem mais links internos) para recuperar a ordem do menu.
- Remove sufixos repetidos do `<title>` (ex.: `" - Nome do Site"`) para deixar o índice limpo.
- Gera `indice.html` na raiz do conteúdo baixado, com tema escuro simples.

## Dependências

- Python 3
- `wget` instalado no sistema

```bash
sudo apt install wget
```

## Uso

```bash
python3 salvar_site.py
```

O script pede a URL interativamente:

```text
URL: https://exemplo.com/docs/
```

A saída é salva em uma pasta nomeada a partir do domínio/caminho (ex.: `exemplo.com_docs/`), e o índice fica em:

```text
<saida>/<host>/<caminho>/indice.html
```

## Observações

- Respeite os termos de uso e o `robots.txt` dos sites; o script passa `-e robots=off` por padrão — remova essa flag se quiser respeitar o robots.
- O download usa `--wait=1` para ser gentil com o servidor.
- Funciona melhor em sites estáticos/documentação com links internos em `<a href="...">`.
