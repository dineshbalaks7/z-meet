"""Disk-backed BM25 using SQLite FTS5; no neural models or corpus-sized Python index."""

import re
import unicodedata


def tokenize(text: str) -> list[str]:
    text = unicodedata.normalize("NFC", text).casefold()
    words, word = [], []
    for character in text:
        if unicodedata.category(character)[0] in "LMN" or character in "_-":
            word.append(character)
        elif word:
            words.append("".join(word))
            word = []
    if word:
        words.append("".join(word))
    result = []
    for word in words:
        if not word.strip("-_"):
            continue
        result.append(word)
        if "-" in word or "_" in word:
            result.extend(part for part in re.split("[-_]", word) if part)
    return result


def encoded_terms(text: str) -> str:
    # FTS5's default tokenizer splits some Indic combining marks. Encoding complete
    # Unicode tokens as ASCII preserves Tamil/Hindi words without normalization loss.
    return " ".join("t" + token.encode("utf-8").hex() for token in tokenize(text))


def match_expression(question: str) -> str:
    stopwords = set("what which who when was were is are the a an did do does about tell me please in on of to for and with from meeting meetings discussed say said என்ன யார் எப்போது என்னென்ன क्या कौन कब है थे में की के को".split())
    terms = ["t" + token.encode("utf-8").hex() for token in tokenize(question) if token not in stopwords]
    return " OR ".join(dict.fromkeys(terms))


class KeywordSearch:
    def __init__(self, repository):
        self.repository = repository

    def search(self, question, scope, filters, limit):
        return self.repository.keyword_search(question, scope, filters, limit)
