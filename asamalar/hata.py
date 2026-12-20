"""Hata metnini sınıflar ve sade Türkçeyle açıklar (Telegram uyarıları ve otomatik yeniden deneme için).

  from asamalar.hata import gecici_mi, acikla, ASAMA_ADI
  gecici_mi("Gemini HTTP 503: ...")  -> True   (bir süre sonra yeniden denenince kendiliğinden geçer)
  acikla("Gemini HTTP 503: ...")     -> "Google'ın ses sunucusu çok yoğun, cevap vermedi."
"""
from __future__ import annotations

import re

ASAMA_ADI = {
    "indir": "Videoyu indirme", "transkript": "Türkçe konuşmayı yazıya dökme", "altyazi_tespit": "Altyazıyı bulma",
    "temizle": "Türkçe altyazıyı silme", "muzik_ayir": "Müziği konuşmadan ayırma", "ceviri": "Çeviri",
    "seslendir": "İspanyolca seslendirme", "kurgu": "Sesi görüntüye oturtma", "montaj": "Videoyu birleştirme",
    "kontrol": "Son kontrol", "teslim": "Teslim",
}

# (desen, açıklama, geçici mi)
_KURALLAR = [
    (r"Gemini HTTP 5\d\d|high demand|UNAVAILABLE|overloaded", "Google'ın ses sunucusu çok yoğun, cevap vermedi.", True),
    (r"günlük kotası doldu|PerDay", "Günlük ücretsiz seslendirme hakkı (10 video) bitti; Türkiye saatiyle ~11:00'de yenilenir.", True),
    (r"Gemini 429|dakikalık sınır", "Google kısa süreliğine bekletti (dakikalık sınır).", True),
    (r"yt-dlp.*(403|Forbidden)", "YouTube videoyu indirmeye izin vermedi (403).", True),
    (r"yt-dlp.*(Sign in|bot|confirm you)", "YouTube bot sandı, indirmeyi engelledi.", True),
    (r"yt-dlp.*(Private|unavailable|removed|deleted)", "Video YouTube'da yok ya da gizli yapılmış.", False),
    (r"yt-dlp", "YouTube'dan video indirilemedi.", True),
    (r"WinError 100(54|60)|timed out|zaman aşımı|ağ hatası|URLError|getaddrinfo|Connection(Reset|Error|Aborted)|RemoteDisconnected",
     "İnternet bağlantısı koptu ya da karşı taraf geç cevap verdi.", True),
    (r"Remotion|render.*(zaman|timeout)|40 dk", "Video birleştirme çok uzun sürdü (bilgisayar o an çok meşguldü).", True),
    (r"ses tonu yükselmiş", "Hızlandırılan bir cümlede ses inceldi (doğal duyulmuyor).", False),
    (r"kırpıl|clipping", "Seste cızırtı/patlama var (ses fazla yüksek).", False),
    (r"Türkçe|turkce", "Videoda silinmemiş Türkçe yazı/ses kaldı.", False),
    (r"MemoryError|bellek", "Bilgisayarın belleği yetmedi.", True),
    (r"No space|disk dolu", "Diskte yer kalmadı.", False),
]


def _kural(metin: str):
    for desen, aciklama, gecici in _KURALLAR:
        if re.search(desen, metin or "", re.I):
            return aciklama, gecici
    return None, False


def gecici_mi(metin: str) -> bool:
    """Bir süre bekleyip yeniden denenince kendiliğinden geçmesi beklenen hata mı?"""
    return _kural(metin)[1]


def acikla(metin: str) -> str:
    return _kural(metin)[0] or "Beklenmeyen bir teknik hata."


def kisa_teknik(metin: str, n: int = 140) -> str:
    """Teknik ayrıntı satırı: JSON gövdesini, satır sonlarını at, kısalt."""
    t = re.sub(r"\s+", " ", (metin or "").split("{")[0]).strip(" :")
    return t[:n] + ("…" if len(t) > n else "")
