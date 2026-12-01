# SPDX-License-Identifier: GPL-3.0-or-later
"""Block 138: werkzeug/release_oeffentlich.py (Whitelist, Ziel, Prüfungen, Bilder, Commit), alles in tmp_path.

Verbotene Adressen und Pfade entstehen erst zur Laufzeit, sonst fände das Skript sie in dieser Datei selbst.
Ohne werkzeug/release_oeffentlich.py (öffentliches Repository) wird der Test übersprungen.
"""
import importlib.util
import io
import os
import subprocess
import sys
from pathlib import Path

import pytest

_PFAD = Path(__file__).resolve().parent.parent / "werkzeug" / "release_oeffentlich.py"
if not _PFAD.exists():
    pytest.skip("werkzeug/release_oeffentlich.py fehlt (öffentliches Repository)", allow_module_level=True)
_spec = importlib.util.spec_from_file_location("release_oeffentlich", _PFAD)
ro = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(ro)

from PIL import Image, PngImagePlugin  # noqa: E402

AT = "@"
NOREPLY_ADRESSE = "123+Tester" + AT + "users.noreply.github.com"
FREMD = "max.muster" + AT + "privat.de"
WHITELIST = {
    "src/werkzeugkontur/__init__.py", "src/werkzeugkontur/modul.py", "tests/test_x.py", "installer/bauen.bat",
    "requirements.txt", "requirements-test.txt", "pyproject.toml", "LICENSE", "README.md", "README.de.md",
    ".github/FUNDING.yml", "LASTENHEFT.md", "LASTENHEFT_SUITE.md", ".gitignore", "start.bat", "pruefen.bat",
    "werkzeug/sprachabgleich.py", "werkzeug/ui_inventar.py", "src/werkzeugkontur/daten.dat",
}
DRAUSSEN = {
    "AUFGABEN.md", "docs/notiz.md", "README.en.md", "werkzeug/release_oeffentlich.py", "werkzeug/anderes.py",
    "Beispielbild/Schere.txt", "protokoll/a.log", ".claude/x.json", "dist/a.txt",
    "src/werkzeugkontur/__pycache__/modul.cpython-312.pyc",
}


def _git(ordner, *argumente):
    return subprocess.run(["git", "-C", str(ordner), "-c", "user.name=T", "-c", f"user.email={NOREPLY_ADRESSE}",
                           "-c", "commit.gpgsign=false", *argumente], check=True, capture_output=True,
                          text=True).stdout


def _schreiben(wurzel, rel, inhalt="x\n"):
    p = wurzel / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    if isinstance(inhalt, bytes):
        p.write_bytes(inhalt)
    else:
        p.write_text(inhalt, encoding="utf-8")
    return p


def _einchecken(quelle, *pfade):
    _git(quelle, "add", "-f", *(pfade or (".",)))
    _git(quelle, "commit", "-q", "-m", "neu")


@pytest.fixture
def quelle(tmp_path):
    q = tmp_path / "privat"
    q.mkdir()
    _git(q, "init", "-q")
    _git(q, "config", "user.email", NOREPLY_ADRESSE)
    _git(q, "config", "core.autocrlf", "false")
    for rel in WHITELIST | DRAUSSEN:
        _schreiben(q, rel)
    _schreiben(q, ".gitignore", "*.dat\n__pycache__/\n")
    _schreiben(q, "src/werkzeugkontur/__init__.py", '__version__ = "9.8.7"\n')
    _einchecken(q)
    _schreiben(q, "src/werkzeugkontur/nicht_versioniert.py")       # untracked: bleibt draußen
    return q


@pytest.fixture
def ziel(tmp_path, quelle):
    """Frisches öffentliches Ziel über --init."""
    z = tmp_path / "oeffentlich"
    ro.ziel_pruefen(quelle, z, init=True)
    return z


def _dateien(ordner):
    return {p.relative_to(ordner).as_posix() for p in ordner.rglob("*") if p.is_file() and ".git" not in p.parts}


def _abbruch(quelle, ziel, muster, **kw):
    with pytest.raises(ro.Abbruch, match=muster):
        ro.erzeugen(ziel, quelle, **kw)


# ---------------------------------------------------------------------------------------------- Whitelist, Quelle

def test_whitelist(quelle, tmp_path):
    z = tmp_path / "neu"
    assert ro.main([str(z), "--init", "--quelle", str(quelle)]) == 0
    assert _dateien(z) == WHITELIST


def test_committeter_stand_und_warnung(quelle, ziel, capsys):
    _schreiben(quelle, "src/werkzeugkontur/modul.py", "geändert, nicht committet\n")
    ro.erzeugen(ziel, quelle)
    assert (ziel / "src/werkzeugkontur/modul.py").read_text(encoding="utf-8") == "x\n"
    assert "Warnung" in capsys.readouterr().err


# ---------------------------------------------------------------------------------------------- Ziel

def test_init_setzt_marker_und_noreply(ziel):
    gitdir = Path(_git(ziel, "rev-parse", "--path-format=absolute", "--git-dir").strip())
    assert (gitdir / ro.MARKER).is_file()
    assert _git(ziel, "config", "user.email").strip() == NOREPLY_ADRESSE


def test_ohne_init_kein_neues_ziel(quelle, tmp_path):
    _abbruch(quelle, tmp_path / "neu", "--init")
    assert not (tmp_path / "neu").exists()


def test_fremdes_repo_bleibt_unberuehrt(quelle, tmp_path):
    fremd = tmp_path / "fremd"
    fremd.mkdir()
    _git(fremd, "init", "-q")
    _schreiben(fremd, "wichtig.txt")
    _einchecken(fremd)
    _abbruch(quelle, fremd, "nicht als öffentliches PasstScho-Repository")
    assert (fremd / "wichtig.txt").is_file()
    with pytest.raises(ro.Abbruch, match="--init nur"):
        ro.erzeugen(fremd, quelle, init=True)


def test_remote_passtscho_wird_erkannt(quelle, tmp_path):
    z = tmp_path / "klon"
    z.mkdir()
    _git(z, "init", "-q")
    _git(z, "remote", "add", "origin", "https://github.com/PeterDerGrosse/PasstScho.git")
    ro.erzeugen(z, quelle)
    assert _dateien(z) == WHITELIST
    _git(z, "remote", "set-url", "origin", "https://github.com/PeterDerGrosse/PasstSchoAlt.git")
    _git(z, "add", "-A", "--force")
    _git(z, "commit", "-q", "-m", "x")
    _abbruch(quelle, z, "nicht als öffentliches")


@pytest.mark.parametrize("art", ["untrackt", "ignoriert", "geaendert"])
def test_unsauberes_ziel_bricht_ab(quelle, ziel, art):
    ro.erzeugen(ziel, quelle, commit=True)
    if art == "untrackt":
        datei = _schreiben(ziel, "meine_notiz.txt")
    elif art == "ignoriert":
        datei = _schreiben(ziel, "src/werkzeugkontur/lokal.dat")    # *.dat steht in .gitignore
    else:
        datei = _schreiben(ziel, "README.md", "eigene Änderung\n")
    _abbruch(quelle, ziel, "nicht sauber")
    assert datei.is_file()


def test_nur_bekannte_dateien_werden_geloescht(quelle, ziel):
    ro.erzeugen(ziel, quelle, commit=True)
    _schreiben(ziel, "veraltet/alt.txt")
    _git(ziel, "add", "veraltet/alt.txt")
    _git(ziel, "commit", "-q", "-m", "alt")
    ro.erzeugen(ziel, quelle)
    assert not (ziel / "veraltet").exists() and _dateien(ziel) == WHITELIST


def test_ziel_im_privaten_repo(quelle, tmp_path):
    _abbruch(quelle, quelle / "unter", "privaten Repository")
    _abbruch(quelle, tmp_path, "privaten Repository")


def test_worktree_des_privaten_repos(quelle, tmp_path):
    wt = tmp_path / "wt"
    _git(quelle, "worktree", "add", "-q", "-b", "feature", str(wt))
    _schreiben(wt, "arbeit.txt")
    _abbruch(quelle, wt, "Worktree des privaten")
    assert (wt / "arbeit.txt").is_file() and (wt / "AUFGABEN.md").is_file()


def _junction(link, ziel):
    erg = subprocess.run(["cmd", "/c", "mklink", "/J", str(link), str(ziel)], capture_output=True)
    if erg.returncode != 0 or not os.path.isjunction(link):
        pytest.skip("Junction ließ sich nicht anlegen")


@pytest.mark.skipif(sys.platform != "win32", reason="Junctions nur unter Windows")
def test_junction_im_ziel(quelle, ziel, tmp_path):
    aussen = tmp_path / "aussen"
    _schreiben(aussen, "schatz.txt")
    _junction(ziel / "link", aussen)
    assert ro.main([str(ziel), "--quelle", str(quelle)]) == 1
    assert (aussen / "schatz.txt").is_file()
    os.rmdir(ziel / "link")


@pytest.mark.skipif(sys.platform != "win32", reason="Junctions nur unter Windows")
def test_ziel_ist_junction(quelle, ziel, tmp_path):
    _junction(tmp_path / "umweg", ziel)
    _abbruch(quelle, tmp_path / "umweg", "Junction")
    os.rmdir(tmp_path / "umweg")


def test_befund_laesst_ziel_unveraendert(quelle, ziel):
    ro.erzeugen(ziel, quelle, commit=True)
    _schreiben(quelle, "src/werkzeugkontur/modul.py", f"# {FREMD}\n")
    _schreiben(quelle, "src/werkzeugkontur/neu.py")
    _einchecken(quelle)
    _abbruch(quelle, ziel, "E-Mail-Adresse")
    assert (ziel / "src/werkzeugkontur/modul.py").read_text(encoding="utf-8") == "x\n"
    assert not (ziel / "src/werkzeugkontur/neu.py").exists()


# ---------------------------------------------------------------------------------------------- Prüfungen

@pytest.mark.parametrize("adresse", [
    FREMD, "a.b" + AT + "firma.com", "x+y" + AT + "sub.domain.org", "peter" + AT + "users.github.com",
    "noreply" + AT + "anthropic.com.evil.de", "Name" + AT + "Example.co",
])
def test_email_verboten(quelle, ziel, adresse):
    _schreiben(quelle, "src/werkzeugkontur/modul.py", f"# Kontakt: {adresse}\n")
    _einchecken(quelle)
    _abbruch(quelle, ziel, "modul.py: E-Mail-Adresse")


@pytest.mark.parametrize("adresse", [
    "noreply" + AT + "anthropic.com", "42+jemand" + AT + "users.noreply.github.com", "name" + AT + "example.com",
    "a" + AT + "host.test",
])
def test_email_erlaubt(quelle, ziel, adresse):
    _schreiben(quelle, "src/werkzeugkontur/modul.py", f"# {adresse}\n@dataclass\n")
    _einchecken(quelle)
    ro.erzeugen(ziel, quelle)


def test_email_in_utf16_binaerdatei(quelle, ziel):
    _schreiben(quelle, "src/werkzeugkontur/schrift.ttf", b"\0\1" + ("a.b" + AT + "firma.de").encode("utf-16-be"))
    _einchecken(quelle)
    _abbruch(quelle, ziel, "schrift.ttf: E-Mail-Adresse")


def test_zufaellige_adresse_in_pixeln_kein_befund(quelle, ziel):
    """Fehlalarm beim ersten echten Lauf (01.12.2026): in den Pixeln eines Hilfebilds stand zufällig etwas wie eine Adresse."""
    zeile = ("x0" + AT + "2.ksh").encode("ascii")
    import struct
    import zlib

    def chunk(art, inhalt):
        return struct.pack(">I", len(inhalt)) + art + inhalt + struct.pack(">I", zlib.crc32(art + inhalt))
    kopf = struct.pack(">IIBBBBB", len(zeile), 1, 8, 0, 0, 0, 0)       # Graustufen, 8 bit
    png = (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", kopf) + chunk(b"IDAT", zlib.compress(b"\0" + zeile, 0))
           + chunk(b"IEND", b""))                                       # Filter 0, ungepackt: Bytes stehen in IDAT
    assert zeile in png and Image.open(io.BytesIO(png)).size == (len(zeile), 1)
    _schreiben(quelle, "installer/hilfe_bilder/de/dunkel/bild.png", png)
    _einchecken(quelle)
    ro.erzeugen(ziel, quelle)
    assert (ziel / "installer/hilfe_bilder/de/dunkel/bild.png").is_file()

@pytest.mark.parametrize("pfad", [
    "C:" + "\\" + "Users" + "\\" + "maxm" + "\\" + "Documents",
    "C:" + "/" + "Users" + "/" + "maxm",
    "C:" + "\\\\" + "Users" + "\\\\" + "maxm",                     # JSON-Schreibweise
    "c:" + "\\" + "users" + "\\" + "maxm",
    "C:" + "\\" + "Benutzer" + "\\" + "maxm",
    "/" + "c/Users/maxm/x",
    "/" + "mnt/c/Users/maxm",
    "/" + "home/maxm/.config",
    "C:" + "\\" + "Users" + "\\" + "user",                          # „user“ und „name“ sind keine Platzhalter mehr
    "C:" + "\\" + "Users" + "\\" + "Name",
])
def test_benutzerpfad(quelle, ziel, pfad):
    _schreiben(quelle, "tests/daten/x.json", f'{{"bild": "{pfad}"}}\n')
    _einchecken(quelle)
    _abbruch(quelle, ziel, "x.json: Benutzerpfad")


def test_platzhalter_benutzer_erlaubt(quelle, ziel):
    _schreiben(quelle, "src/werkzeugkontur/modul.py",
               'A = r"C:' + '\\Users\\Benutzer\\Documents"\nB = "C:' + '/Users/Benutzer/x"\n')
    _einchecken(quelle)
    ro.erzeugen(ziel, quelle)


def test_grosse_datei(quelle, ziel):
    _schreiben(quelle, "src/werkzeugkontur/gross.bin", b"\1" * (5 * 1024 * 1024 + 1))
    _einchecken(quelle)
    _abbruch(quelle, ziel, "gross.bin: Datei größer als 5 MB")


# ---------------------------------------------------------------------------------------------- Bilder

def _exif():
    exif = Image.Exif()
    exif[0x010F] = "Kamera AG"                                   # Make
    exif[0x0112] = 6                                             # Orientation: 90° gedreht
    exif.get_ifd(0x8825).update({1: "N", 2: (48.0, 46.0, 0.0), 3: "E", 4: (9.0, 10.0, 0.0)})
    return exif


def _segment(marke, nutzlast):
    return bytes([0xFF, marke]) + (len(nutzlast) + 2).to_bytes(2, "big") + nutzlast


def _jpeg_voll():
    """JPEG mit EXIF (GPS, Drehung), Kommentar, XMP (APP1) und IPTC/Photoshop (APP13)."""
    puffer = io.BytesIO()
    Image.new("RGB", (40, 20), (200, 30, 30)).save(puffer, "JPEG", exif=_exif(), comment=b"geheim")
    d = puffer.getvalue()
    xmp = _segment(0xE1, b"http://ns.adobe.com/xap/1.0/\0<x:xmpmeta>GPS</x:xmpmeta>")
    iptc = _segment(0xED, b"Photoshop 3.0\0" + b"8BIM\x04\x04\0\0\0\0\0\x05ABCDE")
    return d[:2] + xmp + iptc + d[2:]


def _bilddaten(fmt, **kw):
    puffer = io.BytesIO()
    Image.new("RGB", (40, 20), (10, 120, 30)).save(puffer, fmt, **kw)
    return puffer.getvalue()


def _ohne_metadaten(pfad):
    daten = pfad.read_bytes()
    fmt = ro.bildformat(daten)
    assert ro._metadaten_spuren(daten, fmt) == [], pfad
    with Image.open(pfad) as bild:
        assert not bild.getexif().get_ifd(0x8825) and 0x010F not in bild.getexif()
        assert not any(k in bild.info for k in ("exif", "xmp", "XML:com.adobe.xmp", "comment", "icc_profile"))
        return bild.size


def test_jpeg_alle_metadaten_weg(quelle, ziel):
    daten = _jpeg_voll()
    original = _schreiben(quelle, "src/werkzeugkontur/bilder/foto.jpg", daten)
    _einchecken(quelle)
    ro.erzeugen(ziel, quelle)
    assert original.read_bytes() == daten                         # Original unverändert
    assert _ohne_metadaten(ziel / "src/werkzeugkontur/bilder/foto.jpg") == (20, 40)   # Drehung übernommen


def _pixel(pfad_oder_daten):
    with Image.open(io.BytesIO(pfad_oder_daten) if isinstance(pfad_oder_daten, bytes) else pfad_oder_daten) as b:
        return b.mode, b.size, b.tobytes()


def test_jpeg_ohne_drehung_verlustfrei(quelle, ziel):
    """Foto für Tests (wie Messschieber.jpeg): Metadaten weg, Pixel Byte für Byte gleich."""
    exif = _exif()
    del exif[0x0112]
    puffer = io.BytesIO()
    Image.effect_noise((64, 48), 40).convert("RGB").save(puffer, "JPEG", exif=exif, comment=b"geheim",
                                                          icc_profile=b"\0" * 128, quality=80)
    daten = puffer.getvalue()[:2] + _segment(0xED, b"Photoshop 3.0\0" + b"8BIM") + puffer.getvalue()[2:]
    _schreiben(quelle, "Beispielbild/Messschieber.jpeg", daten)
    _einchecken(quelle)
    ro.erzeugen(ziel, quelle)
    neu = ziel / "Beispielbild/Messschieber.jpeg"
    assert len(neu.read_bytes()) < len(daten) and _ohne_metadaten(neu) == (64, 48)
    assert _pixel(neu) == _pixel(daten)


def test_unbearbeitetes_jpeg_bleibt_gleich(quelle, ziel):
    daten = _bilddaten("JPEG")
    _schreiben(quelle, "Beispielbild/Messschieber.jpeg", daten)
    _einchecken(quelle)
    ro.erzeugen(ziel, quelle)
    assert (ziel / "Beispielbild/Messschieber.jpeg").read_bytes() == daten


@pytest.mark.parametrize("name, daten", [
    ("bild.png", lambda: _bilddaten("PNG", pnginfo=_pnginfo(), exif=_exif())),
    ("bild.tif", lambda: _bilddaten("TIFF", tiffinfo={0x010F: "Kamera AG", 0x0110: "Modell 7", 0x013B: "Max"})),
    ("bild.webp", lambda: _bilddaten("WEBP", exif=_exif(), xmp=b"<x:xmpmeta>GPS</x:xmpmeta>")),
    ("bild.jfif", _jpeg_voll),
    ("falsche_endung.txt", _jpeg_voll),
    ("ohne_endung", lambda: _bilddaten("PNG", pnginfo=_pnginfo())),
    ("bild.gif", lambda: _bilddaten("GIF", comment=b"geheim")),
    ("bild.bmp", lambda: _bilddaten("BMP")),
])
def test_andere_formate_und_endungen(quelle, ziel, name, daten):
    _schreiben(quelle, f"tests/daten/{name}", daten())
    _einchecken(quelle)
    ro.erzeugen(ziel, quelle)
    _ohne_metadaten(ziel / "tests/daten" / name)


def _pnginfo():
    info = PngImagePlugin.PngInfo()
    info.add_text("Author", "Max")
    info.add_itxt("XML:com.adobe.xmp", "<x:xmpmeta>GPS</x:xmpmeta>")
    return info


def test_mpo_wird_einfaches_jpeg(quelle, ziel):
    puffer = io.BytesIO()
    Image.new("RGB", (40, 20)).save(puffer, "MPO", save_all=True, append_images=[Image.new("RGB", (40, 20))],
                                    exif=_exif())
    _schreiben(quelle, "tests/daten/mpo.jpg", puffer.getvalue())
    _einchecken(quelle)
    ro.erzeugen(ziel, quelle)
    with Image.open(ziel / "tests/daten/mpo.jpg") as bild:
        assert bild.format == "JPEG" and getattr(bild, "n_frames", 1) == 1
    _ohne_metadaten(ziel / "tests/daten/mpo.jpg")


@pytest.mark.parametrize("name, daten, grund", [
    ("bild.heic", b"\0\0\0\x18ftypheic\0\0\0\0mif1heic", "HEIF nicht erlaubt"),
    ("foto.avif", b"\0\0\0\x18ftypavif\0\0\0\0mif1avif", "HEIF nicht erlaubt"),
    ("plan.pdf", b"%PDF-1.7\n...", "PDF nicht erlaubt"),
    ("kaputt.png", b"kein Bild", "Bildendung, aber unbekanntes Format"),
    ("bild.jpg", b"\xff\xd8\xff\xe0kaputt", "Bild nicht lesbar"),
    ("icon.svg", b'<svg><image href="data:image/jpeg;base64,AAAA"/></svg>', "eingebettetes Bild"),
])
def test_bild_befunde(quelle, ziel, name, daten, grund):
    _schreiben(quelle, f"src/werkzeugkontur/bilder/{name}", daten)
    _einchecken(quelle)
    _abbruch(quelle, ziel, f"{name}: {grund}")


def test_animiertes_gif(quelle, ziel):
    puffer = io.BytesIO()
    Image.new("RGB", (8, 8), (255, 0, 0)).save(puffer, "GIF", save_all=True, duration=100,
                                               append_images=[Image.new("RGB", (8, 8), (0, 0, 255))])
    _schreiben(quelle, "tests/daten/anim.gif", puffer.getvalue())
    _einchecken(quelle)
    _abbruch(quelle, ziel, "mehreren Bildern")


def test_ico_bleibt(quelle, ziel):
    puffer = io.BytesIO()
    Image.new("RGBA", (32, 32), (1, 2, 3, 255)).save(puffer, "ICO")
    _schreiben(quelle, "src/werkzeugkontur/bilder/app.ico", puffer.getvalue())
    _einchecken(quelle)
    ro.erzeugen(ziel, quelle)
    assert (ziel / "src/werkzeugkontur/bilder/app.ico").read_bytes() == puffer.getvalue()


# ---------------------------------------------------------------------------------------------- Commit

def _log(ordner):
    return _git(ordner, "log", "--format=%an|%ae|%cn|%ce|%s").strip()


def test_commit_mit_noreply(quelle, ziel):
    assert ro.main([str(ziel), "--commit", "--quelle", str(quelle)]) == 0
    assert _log(ziel) == f"PeterDerGrosse|{NOREPLY_ADRESSE}|PeterDerGrosse|{NOREPLY_ADRESSE}|PasstScho 9.8.7"
    assert _git(ziel, "remote").strip() == ""
    assert "src/werkzeugkontur/daten.dat" in _git(ziel, "ls-files")   # trotz *.dat in .gitignore


def test_commit_ziel_ohne_noreply(quelle, ziel):
    _git(ziel, "config", "user.email", FREMD)
    _abbruch(quelle, ziel, "im Zielordner endet nicht", commit=True)
    assert _dateien(ziel) == set()


def test_commit_fremde_adresse_in_historie(quelle, ziel):
    _schreiben(ziel, "LICENSE")
    _git(ziel, "add", "LICENSE")
    subprocess.run(["git", "-C", str(ziel), "-c", "user.name=X", "-c", f"user.email={FREMD}", "-c",
                    "commit.gpgsign=false", "commit", "-q", "-m", "alt"], check=True)
    _abbruch(quelle, ziel, "fremder Adresse", commit=True)


def test_commit_quelle_ohne_noreply(quelle, ziel):
    vorher = _dateien(ziel)
    _git(quelle, "config", "user.email", FREMD)
    _abbruch(quelle, ziel, "privaten Repository endet nicht", commit=True)
    assert _dateien(ziel) == vorher
