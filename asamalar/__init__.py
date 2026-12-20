"""Hattın aşamaları, çalışma sırasıyla. Her modül şunları tanımlar:

  AD        aşamanın adı (durum.json anahtarı)
  ONCEKI    önce "tamam" olması gereken aşamalar
  GIRDILER  is/<id>/ altındaki girdi dosya/klasörleri — içerikleri değişirse aşama yeniden çalışır
            ("@video" = kaynak görüntü dosyası; klasörlerde yalnız dosya adı + boyutu özetlenir)
  CIKTILAR  is/<id>/ altındaki çıktılar
  AYAR      ayarlar.json'daki ilgili bölümler — değişirse aşama yeniden çalışır
  SURUM     aşama kodunun sürümü — davranış değişince artır, eski çıktılar yeniden üretilir
  calistir(v) -> str   işi yapar, kısa not döndürür (Hata / ClaudeBekliyor fırlatabilir)
  dogrula(v)           çıktıyı denetler, sorun varsa Hata fırlatır
  ek_iz(v) -> str      (isteğe bağlı) girdi izine eklenecek değer

Sıra: Claude gerektirmeyen ağır işler (ayırma, temizleme, transkript) çeviriden ÖNCE gelir; böylece hat
çeviri için durduğunda geriye yalnız Claude'un işi ve hızlı aşamalar kalır.
"""
from . import altyazi_tespit, ceviri, indir, kontrol, kurgu, montaj, muzik_ayir, seslendir, temizle, teslim, transkript

SIRA = [indir, muzik_ayir, altyazi_tespit, temizle, transkript, ceviri, seslendir, kurgu, montaj, kontrol, teslim]
