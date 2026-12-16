from lecteur.text import clean_text, excerpt, split_text


def test_markdown_and_links_removed():
    t = "# Titre\n**Bonjour** ! Voir [la doc](https://x.com) et https://y.fr ici.\n- un point\n`code`"
    out = clean_text(t)
    assert "Titre" in out
    assert "Bonjour !" in out
    assert "la doc" in out
    assert "http" not in out and "**" not in out and "`" not in out
    assert "un point" in out and "- " not in out


def test_pdf_lines_and_hyphens_joined():
    t = "Ceci est une phrase coupée\nau milieu par le PDF. Et un exem-\nple."
    assert clean_text(t) == "Ceci est une phrase coupée au milieu par le PDF. Et un exemple."


def test_new_sentence_on_new_line_kept_separate():
    t = "Première phrase.\nDeuxième phrase."
    assert clean_text(t) == "Première phrase.\nDeuxième phrase."


def test_table_cleaned():
    t = "| a | b |\n|---|---|\n| 1 | 2 |"
    out = clean_text(t)
    assert "|" not in out and "---" not in out


def test_split_sizes():
    text = "Une phrase assez longue pour tester le découpage. " * 80
    chunks = split_text(text)
    assert len(chunks[0]) <= 200
    assert all(len(c) <= 1200 for c in chunks)
    assert " ".join(chunks).split() == text.split()


def test_split_very_long_sentence():
    text = "mot " * 1000
    chunks = split_text(text)
    assert all(len(c) <= 1200 for c in chunks)
    assert " ".join(chunks).split() == text.split()


def test_split_ignores_punctuation_only():
    chunks = split_text("... \n — \n Bonjour.")
    assert chunks and all(any(ch.isalnum() for ch in c) for c in chunks)


def test_excerpt():
    assert excerpt("a " * 100, 10).endswith("…")
    assert excerpt("court", 10) == "court"


def test_hotkey_parse():
    from lecteur.hotkeys import MOD_ALT, MOD_CONTROL, MOD_NOREPEAT, parse, pretty
    assert parse("ctrl+alt+k") == (MOD_NOREPEAT | MOD_CONTROL | MOD_ALT, ord("K"))
    assert parse("Ctrl + F5")[1] == 0x74
    assert pretty("ctrl+alt+k") == "Ctrl+Alt+K"
