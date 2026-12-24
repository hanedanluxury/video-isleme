// kurgu.json biçimi — hat.py'nin "kurgu" aşaması yazar, Remotion okur. Bütün zamanlar SANİYE.
// Dosya yolları --public-dir'e (is/<id>/) göredir.

export type Cumle = {
  bas: number; // videoda başladığı an
  kaynakBas: number; // es_ses.wav içinde başladığı an
  kaynakSon: number; // es_ses.wav içinde bittiği an
  hiz: number; // 1.0–1.3
};

export type Altyazi = { bas: number; son: number; metin: string };

// Videodaki Türkçe başlık kartını / ayet levhasını örten İspanyolca kapak (ceviri.json → "kapak" ya da "kapaklar";
// yoksa kurgu.json'da alan hiç yok).
export type Kapak = {
  bas?: number; // görünmeye başladığı saniye (yoksa 0)
  son: number; // bu saniyeye kadar görünür
  kutu: [number, number, number, number]; // x1, y1, x2, y2 — örtülecek bölge
  satirlar: string[];
  // baslik: ilk satır kırmızı şeritte beyaz, sonrakiler altın sarısı (koyu bulanık zemin)
  // levha: taş rengi bulanık zemin, koyu altın tırnaklı yazı, son satır küçük italik (künye: "Sura Al-Kahf, aleya 29")
  stil?: "baslik" | "levha";
};

export type Kurgu = {
  fps: number;
  genislik: number;
  yukseklik: number;
  sure: number;
  video: string; // sessiz görüntü, ör. "kaynak/video.mp4"
  muzik: string | null; // Demucs'un ayırdığı müzik, ör. "muzik.wav" (null: müzik yok)
  ses: string | null; // İspanyolca seslendirme: "es_ses_kurgu.wav" (sesHazir) ya da eski "es_ses.wav"
  // true: ses izi zaman çizelgesine hazır yerleştirilmiş, hızlandırma tonu koruyarak yapılmış → tek parça çalınır.
  // (Remotion'un playbackRate'i tonu yükseltiyordu; toneFrequency Windows'ta render'ı çökertti.)
  sesHazir?: boolean;
  cumleler: Cumle[];
  altyazilar: Altyazi[];
  bant: [number, number, number, number] | null; // x1, y1, x2, y2 — gömülü altyazı bandı
  yama: { dizin: string; kareler: number[] } | null; // temizlenmiş bant kareleri: <dizin>/<kare>.jpg
  muzikSeviye: { konusma: number; ara: number };
  kapaklar?: Kapak[];
  altyaziGizle?: boolean; // reels için kapaklı ama altyazısız temiz video (reels_isle.py, 2026-12-24)
};
