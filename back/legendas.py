"""Peça: BACK. Monta o texto corrido (TXT) e a legenda (SRT) a partir dos trechos."""

import textwrap

LETRAS_POR_LINHA = 42
SEGUNDOS_POR_LEGENDA = 6


def paragrafos(trechos):
    """Junta os trechos e abre um parágrafo novo quando há uma pausa depois de um ponto."""
    blocos, atual, fim = [], [], None
    for trecho in trechos:
        if atual and atual[-1].endswith((".", "!", "?")) and trecho["inicio"] - fim >= 1.5:
            blocos.append(" ".join(atual))
            atual = []
        atual.append(trecho["texto"])
        fim = trecho["fim"]
    if atual:
        blocos.append(" ".join(atual))
    return blocos


def txt(trechos):
    return "\r\n\r\n".join(paragrafos(trechos)) + "\r\n"


def _relogio(segundos):
    milesimos = round(segundos * 1000)
    horas, milesimos = divmod(milesimos, 3_600_000)
    minutos, milesimos = divmod(milesimos, 60_000)
    segundos, milesimos = divmod(milesimos, 1000)
    return f"{horas:02d}:{minutos:02d}:{segundos:02d},{milesimos:03d}"


def _legendas(trechos):
    """Divide em legendas curtas, usando o tempo de cada palavra."""
    palavras = [p for t in trechos for p in
                (t["palavras"] or [{"inicio": t["inicio"], "fim": t["fim"], "palavra": t["texto"]}])]
    grupo = []
    for palavra in palavras:
        if grupo:
            texto = " ".join(p["palavra"] for p in grupo)
            if (len(texto) + 1 + len(palavra["palavra"]) > 2 * LETRAS_POR_LINHA - 6
                    or palavra["fim"] - grupo[0]["inicio"] > SEGUNDOS_POR_LEGENDA
                    or palavra["inicio"] - grupo[-1]["fim"] > 0.8
                    or (len(texto) > 25 and texto.endswith((".", "!", "?")))):
                yield grupo
                grupo = []
        grupo.append(palavra)
    if grupo:
        yield grupo


def _em_linhas(grupo):
    return textwrap.fill(" ".join(p["palavra"] for p in grupo), LETRAS_POR_LINHA,
                         break_long_words=False, break_on_hyphens=False)


def _sem_sobras(grupos):
    """Junta à legenda anterior uma sobra de até duas palavras, que só piscaria na tela."""
    prontos = []
    for grupo in grupos:
        if prontos and len(grupo) <= 2 and grupo[0]["inicio"] - prontos[-1][-1]["fim"] <= 0.8:
            junto = prontos[-1] + grupo
            if _em_linhas(junto).count("\n") <= 1:
                prontos[-1] = junto
                continue
        prontos.append(grupo)
    return prontos


def srt(trechos):
    partes = []
    for numero, grupo in enumerate(_sem_sobras(_legendas(trechos)), 1):
        partes.append(f"{numero}\n{_relogio(grupo[0]['inicio'])} --> {_relogio(grupo[-1]['fim'])}\n{_em_linhas(grupo)}\n")
    return "\n".join(partes).replace("\n", "\r\n")
