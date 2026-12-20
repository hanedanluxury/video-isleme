// Video Üretme projesindeki ayarlar (Remotion 4.0.443, Node 24).
// Render komutu hat.py'den gelir:
//   npx remotion render src/index.ts Ceviri <çıktı.mp4> --props=<is/id/kurgu.json> --public-dir=<is/id>
import { Config } from "@remotion/cli/config";

Config.setVideoImageFormat("jpeg");
Config.setOverwriteOutput(true);
Config.setCodec("h264");
Config.setCrf(18);
Config.overrideWebpackConfig((c) => ({
  ...c,
  // Node.js 24'te Webpack WASM hash FileSystemInfo çökmesini önler (Video Üretme'den)
  cache: false,
  output: { ...c.output, hashFunction: "xxhash64" },
}));
