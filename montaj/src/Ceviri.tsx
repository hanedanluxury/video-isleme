import { Audio, Video } from "@remotion/media";
import { AbsoluteFill, Img, Sequence, interpolate, staticFile, useCurrentFrame, useVideoConfig } from "remotion";
import type { Altyazi, Kapak, Kurgu } from "./tipler";

// Yazı tipi (2026-12-20): Windows'un Segoe UI'ı Linux/Colab'da yok → her yerde aynı sonuç için açık lisanslı, Segoe UI ölçülü
// Selawik (montaj/yazitipi/, SIL OFL). SİSTEME KURULU olmalı (laptop: kullanıcı yazı tipleri; Colab: ~/.fonts + fc-cache — isci.py).
// Sayfa içinden FontFace/delayRender ile yükleme Colab'da bazı sekmelerde hiç bitmedi (kare 98/415'te 2 dk zaman aşımı) → kaldırıldı.
const YAZI = "Selawik, 'Segoe UI', Arial, sans-serif";

const RAMPA = 0.3; // müzik seviyesinin konuşma başında/sonunda geçiş süresi (sn)

// İspanyolca sesin duyulduğu aralıklar (sn): müzik bu aralıklarda kısılır.
const konusmaAraliklari = (k: Kurgu): [number, number][] =>
  k.cumleler.map((c) => [c.bas, c.bas + (c.kaynakSon - c.kaynakBas) / c.hiz]);

const muzikSeviyesi = (t: number, araliklar: [number, number][], k: Kurgu) => {
  const { konusma, ara } = k.muzikSeviye;
  let yakinlik = 0; // 1 = konuşmanın içinde, 0 = konuşmadan RAMPA kadar uzak
  for (const [a, b] of araliklar) {
    const d = t < a ? a - t : t > b ? t - b : 0;
    yakinlik = Math.max(yakinlik, interpolate(d, [0, RAMPA], [1, 0], { extrapolateRight: "clamp" }));
  }
  return ara + (konusma - ara) * yakinlik;
};

const AltyaziKutusu: React.FC<{ a: Altyazi; k: Kurgu }> = ({ a, k }) => {
  const boy = Math.round(k.yukseklik * 0.034);
  // Gömülü Türkçe altyazının bandı varsa İspanyolca aynı banda (altına hizalı); yoksa alt üçte bir.
  const alt = k.bant ? k.yukseklik - k.bant[3] : Math.round(k.yukseklik * 0.22);
  return (
    <AbsoluteFill style={{ justifyContent: "flex-end", alignItems: "center", paddingBottom: alt }}>
      <div
        style={{
          maxWidth: k.genislik * 0.86,
          textAlign: "center",
          textWrap: "balance", // satırlar dengeli bölünsün: "un / camello." gibi tek kelime alt satırda kalmasın
          color: "white",
          fontFamily: YAZI,
          fontWeight: 700,
          fontSize: boy,
          lineHeight: 1.25,
          WebkitTextStroke: `${Math.max(2, Math.round(boy / 14))}px black`,
          paintOrder: "stroke fill",
          textShadow: "0 2px 6px rgba(0,0,0,0.6)",
        }}
      >
        {a.metin}
      </div>
    </AbsoluteFill>
  );
};

// Türkçe başlık kartının üstüne: güçlü bulanıklık + koyulaştırma, üstüne İspanyolca başlık (orijinal üsluba yakın).
const KapakKarti: React.FC<{ kapak: Kapak; k: Kurgu }> = ({ kapak, k }) => {
  const [x1, y1, x2, y2] = kapak.kutu;
  const g = x2 - x1;
  if (kapak.stil === "levha") {
    const b = Math.round(Math.min(k.genislik * 0.06, g * 0.085));
    return (
      <div
        style={{
          position: "absolute", left: x1, top: y1, width: g, height: y2 - y1,
          backdropFilter: "blur(30px)", WebkitBackdropFilter: "blur(30px)", background: "rgba(228,216,194,0.62)",
          borderRadius: 18, display: "flex", flexDirection: "column", alignItems: "center", justifyContent: "center",
          gap: Math.round(b * 0.35), padding: Math.round(b * 0.5),
        }}
      >
        {kapak.satirlar.map((s, i) => {
          const kunye = i === kapak.satirlar.length - 1 && kapak.satirlar.length > 1;
          return (
            <div
              key={i}
              style={{
                color: "#8a5a12", fontFamily: "Georgia, 'Times New Roman', serif", fontWeight: kunye ? 400 : 700,
                fontStyle: kunye ? "italic" : "normal", fontSize: kunye ? Math.round(b * 0.6) : b, lineHeight: 1.15,
                textAlign: "center", textWrap: "balance", textShadow: "0 1px 2px rgba(255,255,255,0.6)",
              }}
            >
              {s}
            </div>
          );
        })}
      </div>
    );
  }
  const boy = Math.round(Math.min(k.genislik * 0.085, g * 0.11)); // dar kutuda yazı taşmasın
  const yazi = (renk: string): React.CSSProperties => ({
    color: renk,
    fontFamily: YAZI,
    fontWeight: 900,
    fontSize: boy,
    lineHeight: 1.05,
    textTransform: "uppercase",
    textAlign: "center",
    textWrap: "balance",
    WebkitTextStroke: `${Math.round(boy / 12)}px #1a0d05`,
    paintOrder: "stroke fill",
    textShadow: "0 6px 14px rgba(0,0,0,0.7)",
  });
  return (
    <div
      style={{
        position: "absolute", left: x1, top: y1, width: g, height: y2 - y1,
        backdropFilter: "blur(34px)", WebkitBackdropFilter: "blur(34px)", background: "rgba(10,6,3,0.35)",
        borderRadius: 24, display: "flex", flexDirection: "column", alignItems: "center", justifyContent: "center",
        gap: Math.round(boy * 0.25), padding: Math.round(boy * 0.3),
      }}
    >
      {kapak.satirlar.map((s, i) =>
        i === 0 ? (
          <div key={i} style={{ background: "#b3121b", padding: `${Math.round(boy * 0.08)}px ${Math.round(boy * 0.4)}px`, borderRadius: 10 }}>
            <div style={{ ...yazi("white"), fontSize: Math.round(boy * 0.8) }}>{s}</div>
          </div>
        ) : (
          <div key={i} style={yazi("#ffc23d")}>{s}</div>
        ),
      )}
    </div>
  );
};

const Yama: React.FC<{ k: Kurgu }> = ({ k }) => {
  const kare = useCurrentFrame();
  if (!k.yama || !k.bant || !k.yama.kareler.includes(kare)) return null;
  const [x1, y1, x2, y2] = k.bant;
  return (
    <Img
      src={staticFile(`${k.yama.dizin}/${kare}.jpg`)}
      style={{ position: "absolute", left: x1, top: y1, width: x2 - x1, height: y2 - y1 }}
    />
  );
};

export const Ceviri: React.FC<Kurgu> = (k) => {
  const { fps } = useVideoConfig();
  const araliklar = konusmaAraliklari(k);
  const kare = (s: number) => Math.round(s * fps);
  return (
    <AbsoluteFill style={{ backgroundColor: "black" }}>
      <Video src={staticFile(k.video)} muted style={{ width: "100%", height: "100%" }} />
      <Yama k={k} />
      {(k.kapaklar ?? []).map((kp, i) => (
        <Sequence key={`k${i}`} from={kare(kp.bas ?? 0)} durationInFrames={Math.max(1, kare(kp.son) - kare(kp.bas ?? 0))}>
          <KapakKarti kapak={kp} k={k} />
        </Sequence>
      ))}
      {k.muzik ? <Audio src={staticFile(k.muzik)} volume={(f) => muzikSeviyesi(f / fps, araliklar, k)} /> : null}
      {k.ses && k.sesHazir ? <Audio src={staticFile(k.ses)} /> : null}
      {k.ses && !k.sesHazir
        ? k.cumleler.map((c, i) => (
            <Sequence
              key={`s${i}`}
              from={kare(c.bas)}
              durationInFrames={Math.ceil(((c.kaynakSon - c.kaynakBas) / c.hiz) * fps) + 2}
            >
              <Audio
                src={staticFile(k.ses as string)}
                trimBefore={kare(c.kaynakBas)}
                trimAfter={kare(c.kaynakSon)}
                playbackRate={c.hiz}
              />
            </Sequence>
          ))
        : null}
      {(k.altyaziGizle ? [] : k.altyazilar).map((a, i) => (
        <Sequence key={`a${i}`} from={kare(a.bas)} durationInFrames={Math.max(1, kare(a.son) - kare(a.bas))}>
          <AltyaziKutusu a={a} k={k} />
        </Sequence>
      ))}
    </AbsoluteFill>
  );
};
