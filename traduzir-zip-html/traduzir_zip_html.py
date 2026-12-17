#!/usr/bin/env python3
"""
Tradutor genérico de sites estáticos (HTML dentro de um ZIP).

Ao executar, o script pergunta:
  1. o nome do ZIP (com ou sem ".zip");
  2. a sigla do idioma original dos conteúdos (ex.: en, pt, fr);
  3. a sigla do idioma para o qual traduzir (ex.: pt, es, de).

O resultado é salvo como "<nome_do_zip>_<sigla_destino>.zip".
Exemplo: textual.textualize.io.zip (en -> pt) => textual.textualize.io_pt.zip

Dependências: pip install requests beautifulsoup4 lxml tqdm
"""

import json
import os
import re
import sys
import time
import zipfile

import requests
from bs4 import BeautifulSoup, Comment, NavigableString
from tqdm import tqdm

# --------------------------------------------------------------------------
# Idiomas aceitos (apenas siglas)
# --------------------------------------------------------------------------
IDIOMAS = {
    "af": "africâner", "ar": "árabe", "bg": "búlgaro", "bn": "bengali",
    "ca": "catalão", "cs": "tcheco", "da": "dinamarquês", "de": "alemão",
    "el": "grego", "en": "inglês", "es": "espanhol", "et": "estoniano",
    "fa": "persa", "fi": "finlandês", "fr": "francês", "he": "hebraico",
    "hi": "hindi", "hr": "croata", "hu": "húngaro", "id": "indonésio",
    "it": "italiano", "ja": "japonês", "ko": "coreano", "lt": "lituano",
    "lv": "letão", "nl": "holandês", "no": "norueguês", "pl": "polonês",
    "pt": "português", "ro": "romeno", "ru": "russo", "sk": "eslovaco",
    "sl": "esloveno", "sr": "sérvio", "sv": "sueco", "sw": "suaíli",
    "th": "tailandês", "tr": "turco", "uk": "ucraniano", "vi": "vietnamita",
    "zh-CN": "chinês simplificado", "zh-TW": "chinês tradicional",
}
IDIOMAS_LOWER = {sigla.lower(): sigla for sigla in IDIOMAS}
EXEMPLOS = ["en", "pt", "es", "fr", "de", "it", "ja", "zh-CN"]

# --------------------------------------------------------------------------
# Configurações gerais
# --------------------------------------------------------------------------
IGNORAR_TAGS = {"script", "style", "svg", "path", "noscript", "code", "pre"}
CLASSES_COMENTARIOS = {"c", "c1", "cm", "ch", "cs"}

REGEX_COMENTARIO = re.compile(r"^(\s*(?:#+|//+|/\*+|\*+)\s*)(.*?)(\s*\*/\s*)?$", re.DOTALL)
REGEX_ANOTACAO_MKDOCS = re.compile(r"^\s*#\s*\(\d+\)!?\s*$")

SEPARADOR = "\n⟦999⟧\n"
REGEX_SEPARADOR = re.compile(r"\s*⟦\s*999\s*⟧\s*")

SESSION = requests.Session()
SESSION.headers.update({
    "User-Agent": (
        "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
    ),
    "Accept": "*/*",
})


# --------------------------------------------------------------------------
# Perguntas ao usuário
# --------------------------------------------------------------------------
def mostrar_lista_completa() -> None:
    print("\nSiglas disponíveis:")
    itens = [f"{sigla} ({nome})" for sigla, nome in IDIOMAS.items()]
    for i in range(0, len(itens), 3):
        print("  " + "   ".join(f"{x:<26}" for x in itens[i:i + 3]))
    print()


def perguntar_zip() -> str:
    while True:
        bruto = input("Nome do arquivo ZIP (ex.: meu_site.zip): ").strip().strip("\"'")
        if not bruto:
            print("  Informe um nome.")
            continue
        caminho = bruto
        if not os.path.isfile(caminho) and os.path.isfile(caminho + ".zip"):
            caminho = caminho + ".zip"
        if not os.path.isfile(caminho):
            print(f"  Arquivo '{bruto}' não encontrado. Tente novamente.")
            continue
        if not zipfile.is_zipfile(caminho):
            print(f"  '{caminho}' não é um ZIP válido.")
            continue
        return caminho


def perguntar_idioma(descricao: str) -> str:
    exemplos = ", ".join(f"{s} ({IDIOMAS[s]})" for s in EXEMPLOS)
    print(f"\n{descricao}")
    print(f"  Use apenas a sigla. Exemplos: {exemplos}")
    print("  Digite '?' para ver todas as siglas disponíveis.")
    while True:
        valor = input("  Sigla: ").strip()
        if valor == "?":
            mostrar_lista_completa()
            continue
        sigla = IDIOMAS_LOWER.get(valor.lower())
        if sigla:
            return sigla
        print(f"  '{valor}' não é uma sigla válida. Digite '?' para ver a lista.")


def montar_nome_saida(caminho_zip: str, destino: str) -> str:
    base = caminho_zip[:-4] if caminho_zip.lower().endswith(".zip") else caminho_zip
    return f"{base}_{destino}.zip"


# --------------------------------------------------------------------------
# Cache (um arquivo por par de idiomas, para não misturar traduções)
# --------------------------------------------------------------------------
def carregar_cache(arquivo: str) -> dict:
    if os.path.exists(arquivo):
        try:
            with open(arquivo, "r", encoding="utf-8") as f:
                return json.load(f)
        except (json.JSONDecodeError, OSError):
            print(f"[Aviso] Cache '{arquivo}' ilegível. Começando um novo.")
    return {}


def salvar_cache(cache: dict, arquivo: str) -> None:
    with open(arquivo, "w", encoding="utf-8") as f:
        json.dump(cache, f, ensure_ascii=False, indent=2)


# --------------------------------------------------------------------------
# Extração do HTML
# --------------------------------------------------------------------------
def deve_traduzir_texto(texto: str) -> bool:
    limpo = texto.strip()
    return bool(limpo) and any(c.isalpha() for c in limpo)


def extrair_alvos_html(soup: BeautifulSoup):
    alvos = []

    for elemento in soup.find_all(string=True):
        if isinstance(elemento, Comment):
            continue
        if any(parent.name in IGNORAR_TAGS for parent in elemento.parents):
            continue
        texto = str(elemento)
        if deve_traduzir_texto(texto):
            alvos.append(("texto", elemento, texto.strip()))

    # Comentários dentro de blocos de código (traduz só o comentário)
    for pre in soup.find_all("pre"):
        for span in pre.find_all("span", class_=lambda c: c and bool(set(c) & CLASSES_COMENTARIOS)):
            if span.string and isinstance(span.string, NavigableString):
                bruto = str(span.string)
                if REGEX_ANOTACAO_MKDOCS.match(bruto):
                    continue
                m = REGEX_COMENTARIO.match(bruto)
                if m:
                    prefixo, miolo, sufixo = m.group(1), m.group(2), m.group(3) or ""
                    if deve_traduzir_texto(miolo):
                        alvos.append(("comentario", (span, prefixo, sufixo), miolo.strip()))

    for tag in soup.find_all(attrs={"title": True}):
        if tag.name not in {"script", "style"} and deve_traduzir_texto(tag["title"]):
            alvos.append(("attr_title", tag, tag["title"].strip()))

    for tag in soup.find_all("img", attrs={"alt": True}):
        if deve_traduzir_texto(tag["alt"]):
            alvos.append(("attr_alt", tag, tag["alt"].strip()))

    return alvos


# --------------------------------------------------------------------------
# Motores de tradução
# --------------------------------------------------------------------------
def chamar_google_gtx(texto: str, origem: str, destino: str) -> str:
    """Envia o texto via POST para o endpoint GTX (aceita blocos grandes)."""
    url = "https://translate.googleapis.com/translate_a/single"
    params = {"client": "gtx", "sl": origem, "tl": destino, "dt": "t"}
    resp = SESSION.post(url, params=params, data={"q": texto}, timeout=20)
    resp.raise_for_status()
    dados = resp.json()
    return "".join(parte[0] for parte in dados[0] if parte and parte[0])


def chamar_mymemory(texto: str, origem: str, destino: str) -> str:
    """Fallback gratuito caso o IP atual esteja bloqueado no Google."""
    url = "https://api.mymemory.translated.net/get"
    resp = SESSION.get(url, params={"q": texto, "langpair": f"{origem}|{destino}"}, timeout=20)
    resp.raise_for_status()
    dados = resp.json()
    trad = dados.get("responseData", {}).get("translatedText", "")
    if not trad or "MYMEMORY WARNING" in trad.upper():
        raise RuntimeError("Limite do MyMemory atingido")
    return trad


def dividir_texto(texto: str, limite: int) -> list[str]:
    """Divide um texto longo em pedaços <= limite, preferindo quebrar em frases."""
    if len(texto) <= limite:
        return [texto]
    frases = re.split(r"(?<=[.!?])\s+", texto)
    pedacos, atual = [], ""
    for frase in frases:
        while len(frase) > limite:  # frase gigante: corte duro
            if atual:
                pedacos.append(atual)
                atual = ""
            pedacos.append(frase[:limite])
            frase = frase[limite:]
        if len(atual) + len(frase) + 1 > limite and atual:
            pedacos.append(atual)
            atual = frase
        else:
            atual = f"{atual} {frase}".strip()
    if atual:
        pedacos.append(atual)
    return pedacos


def traduzir_unico(texto: str, origem: str, destino: str, usar_mymemory: bool):
    """Traduz um único trecho. Devolve None se falhar (para não gravar no cache)."""
    for tentativa in range(4):
        try:
            time.sleep(0.5)
            if not usar_mymemory:
                return chamar_google_gtx(texto, origem, destino) or None
            partes = [chamar_mymemory(p, origem, destino) for p in dividir_texto(texto, 450)]
            return " ".join(partes) or None
        except Exception:
            time.sleep(3 * (tentativa + 1))
    return None


def traduzir_lote_seguro(textos: list[str], cache: dict, arquivo_cache: str,
                         origem: str, destino: str) -> None:
    pendentes = [t for t in dict.fromkeys(textos) if t not in cache]
    if not pendentes:
        return

    # Descobre qual motor está livre para o IP atual
    usar_mymemory = False
    try:
        teste = chamar_google_gtx("Hello world", "en", destino if destino != "en" else "pt")
        print(f"Motor ativo: Google GTX (teste OK: '{teste}')")
    except Exception as e:
        print(f"[Aviso] Google GTX indisponível neste IP ({e}). Alternando para MyMemory...")
        usar_mymemory = True

    limite_chars = 450 if usar_mymemory else 1800
    limite_itens = 8 if usar_mymemory else 25

    lotes, lote_atual, tamanho_atual = [], [], 0
    for t in pendentes:
        custo = len(t) + len(SEPARADOR)
        if custo > limite_chars:
            if lote_atual:
                lotes.append(lote_atual)
                lote_atual, tamanho_atual = [], 0
            lotes.append([t])
            continue

        if lote_atual and (tamanho_atual + custo > limite_chars or len(lote_atual) >= limite_itens):
            lotes.append(lote_atual)
            lote_atual, tamanho_atual = [t], custo
        else:
            lote_atual.append(t)
            tamanho_atual += custo
    if lote_atual:
        lotes.append(lote_atual)

    falhas = 0
    for lote in tqdm(lotes, desc="Traduzindo lotes", leave=False):
        if len(lote) == 1:
            trad = traduzir_unico(lote[0], origem, destino, usar_mymemory)
            if trad is None:
                falhas += 1
            else:
                cache[lote[0]] = trad
                salvar_cache(cache, arquivo_cache)
            continue

        bloco = SEPARADOR.join(lote)
        sucesso_bloco = False

        for tentativa in range(3):
            try:
                time.sleep(1.0)
                traduzido_bloco = (
                    chamar_mymemory(bloco, origem, destino) if usar_mymemory
                    else chamar_google_gtx(bloco, origem, destino)
                )
                partes = REGEX_SEPARADOR.split(traduzido_bloco)
                if len(partes) == len(lote):
                    for orig, trad in zip(lote, partes):
                        cache[orig] = trad.strip() if trad.strip() else orig
                    salvar_cache(cache, arquivo_cache)
                    sucesso_bloco = True
                break  # separadores desalinhados: cai para tradução individual
            except Exception as e:
                espera = 8 * (tentativa + 1)
                print(f"\n[Aviso] Erro no lote ({e}). Aguardando {espera}s...")
                time.sleep(espera)

        if not sucesso_bloco:
            for item in lote:
                if item in cache:
                    continue
                trad = traduzir_unico(item, origem, destino, usar_mymemory)
                if trad is None:
                    falhas += 1
                else:
                    cache[item] = trad
            salvar_cache(cache, arquivo_cache)

    if falhas:
        print(f"[Aviso] {falhas} trecho(s) não puderam ser traduzidos e ficaram no original. "
              f"Execute o script de novo para tentar apenas esses (o cache guarda o resto).")


def preservar_espacos(original: str, traduzido: str) -> str:
    espaco_ini = original[: len(original) - len(original.lstrip())]
    espaco_fim = original[len(original.rstrip()):]
    return f"{espaco_ini}{traduzido}{espaco_fim}"


# --------------------------------------------------------------------------
# Processamento do ZIP
# --------------------------------------------------------------------------
def processar_zip(input_zip: str, output_zip: str, origem: str, destino: str) -> None:
    arquivo_cache = f"traducao_cache_{origem}_{destino}.json"
    cache = carregar_cache(arquivo_cache)

    with zipfile.ZipFile(input_zip, "r") as zin:
        entradas = zin.infolist()
        htmls_parseados = {}
        todos_textos = []

        print("\n1/3 Lendo e analisando os arquivos HTML do ZIP...")
        for info in entradas:
            if not info.is_dir() and info.filename.lower().endswith((".html", ".htm")):
                conteudo = zin.read(info.filename).decode("utf-8", errors="replace")
                soup = BeautifulSoup(conteudo, "lxml")

                if soup.html and soup.html.get("lang"):
                    soup.html["lang"] = destino

                alvos = extrair_alvos_html(soup)
                htmls_parseados[info.filename] = (soup, alvos)
                todos_textos.extend(texto for _, _, texto in alvos)

        if not htmls_parseados:
            print("Nenhum arquivo .html/.htm encontrado no ZIP. Nada a traduzir.")
            return

        print(f"    {len(htmls_parseados)} arquivo(s) HTML encontrado(s).")
        print(f"2/3 Traduzindo {len(set(todos_textos))} trechos únicos "
              f"({origem} -> {destino}, cache atual: {len(cache)})...")
        traduzir_lote_seguro(todos_textos, cache, arquivo_cache, origem, destino)

        print(f"3/3 Aplicando traduções e gerando {output_zip}...")
        with zipfile.ZipFile(output_zip, "w", compression=zipfile.ZIP_DEFLATED) as zout:
            for info in entradas:
                if info.is_dir():
                    continue

                if info.filename in htmls_parseados:
                    soup, alvos = htmls_parseados[info.filename]
                    for tipo, alvo, chave in alvos:
                        traducao = cache.get(chave, chave)

                        if tipo == "texto":
                            novo_texto = preservar_espacos(str(alvo), traducao)
                            alvo.replace_with(NavigableString(novo_texto))
                        elif tipo == "comentario":
                            span, prefixo, sufixo = alvo
                            span.string.replace_with(NavigableString(f"{prefixo}{traducao}{sufixo}"))
                        elif tipo == "attr_title":
                            alvo["title"] = traducao
                        elif tipo == "attr_alt":
                            alvo["alt"] = traducao

                    zout.writestr(info.filename, str(soup).encode("utf-8"))
                else:
                    zout.writestr(info.filename, zin.read(info.filename))

    print(f"\nConcluído! Arquivo salvo em: {output_zip}")


def main() -> None:
    print("=== Tradutor de ZIP com HTML ===\n")
    input_zip = perguntar_zip()
    origem = perguntar_idioma("Idioma ORIGINAL dos conteúdos:")
    destino = perguntar_idioma("Idioma PARA O QUAL deseja traduzir:")

    if origem == destino:
        print("\nO idioma original e o de destino são iguais. Nada a fazer.")
        sys.exit(0)

    output_zip = montar_nome_saida(input_zip, destino)
    print(f"\nEntrada : {input_zip}")
    print(f"Idiomas : {origem} ({IDIOMAS[origem]}) -> {destino} ({IDIOMAS[destino]})")
    print(f"Saída   : {output_zip}")

    if os.path.exists(output_zip):
        resp = input(f"\n'{output_zip}' já existe e será sobrescrito. Continuar? [s/N]: ").strip().lower()
        if resp not in {"s", "sim", "y", "yes"}:
            print("Cancelado.")
            sys.exit(0)

    processar_zip(input_zip, output_zip, origem, destino)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\nInterrompido pelo usuário. O cache foi mantido; basta executar de novo para continuar.")
