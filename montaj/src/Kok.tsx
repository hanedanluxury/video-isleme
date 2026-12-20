import { Composition } from "remotion";
import { Ceviri } from "./Ceviri";
import type { Kurgu } from "./tipler";

// Gerçek değerler render'da --props=<kurgu.json> ile gelir; bunlar yalnız Studio önizlemesi içindir.
const ornek: Kurgu = {
  fps: 30,
  genislik: 1080,
  yukseklik: 1920,
  sure: 5,
  video: "kaynak/video.mp4",
  muzik: null,
  ses: null,
  cumleler: [],
  altyazilar: [{ bas: 0.5, son: 4.5, metin: "¿Sabías que en el abdomen de una araña funciona un laboratorio?" }],
  bant: null,
  yama: null,
  muzikSeviye: { konusma: 0.1, ara: 0.24 },
};

export const Kok: React.FC = () => (
  <Composition
    id="Ceviri"
    component={Ceviri}
    defaultProps={ornek}
    calculateMetadata={({ props }) => ({
      fps: props.fps,
      width: props.genislik,
      height: props.yukseklik,
      durationInFrames: Math.max(1, Math.round(props.sure * props.fps)),
    })}
  />
);
