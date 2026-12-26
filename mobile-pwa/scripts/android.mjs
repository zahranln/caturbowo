// Membuat ulang proyek Android (folder android/) dari dist/ lalu menyesuaikan ikon, splash & versi.
import fs from "node:fs";
import path from "node:path";
import { execSync } from "node:child_process";

const ROOT = process.cwd();
const ANDROID = path.join(ROOT, "android");
const MAIN = path.join(ANDROID, "app", "src", "main");
const RES = path.join(MAIN, "res");

function patch(file, from, to) {
  const src = fs.readFileSync(file, "utf-8");
  if (!src.includes(from)) throw new Error(`Teks "${from}" tidak ditemukan di ${file}`);
  fs.writeFileSync(file, src.replace(from, to));
}

fs.rmSync(ANDROID, { recursive: true, force: true });
execSync("npx cap add android", { cwd: ROOT, stdio: "inherit" });

// Ikon: pakai ikon PWA, diberi jarak tepi agar tidak terpotong bentuk ikon launcher.
fs.copyFileSync(path.join(ROOT, "dist", "icons", "icon-512.png"), path.join(RES, "drawable", "app_icon.png"));
const icon = `<?xml version="1.0" encoding="utf-8"?>
<adaptive-icon xmlns:android="http://schemas.android.com/apk/res/android">
    <background android:drawable="@color/ic_launcher_background"/>
    <foreground><inset android:drawable="@drawable/app_icon" android:inset="17%"/></foreground>
</adaptive-icon>
`;
for (const name of ["ic_launcher.xml", "ic_launcher_round.xml"]) {
  fs.writeFileSync(path.join(RES, "mipmap-anydpi-v26", name), icon);
}
fs.writeFileSync(
  path.join(RES, "values", "ic_launcher_background.xml"),
  `<?xml version="1.0" encoding="utf-8"?>\n<resources>\n    <color name="ic_launcher_background">#161512</color>\n</resources>\n`
);

// Splash: ganti gambar bawaan Capacitor dengan warna latar aplikasi.
for (const dir of fs.readdirSync(RES)) {
  if (dir.startsWith("drawable")) fs.rmSync(path.join(RES, dir, "splash.png"), { force: true });
}
fs.writeFileSync(
  path.join(RES, "drawable", "splash.xml"),
  `<?xml version="1.0" encoding="utf-8"?>\n<shape xmlns:android="http://schemas.android.com/apk/res/android">\n    <solid android:color="#161512"/>\n</shape>\n`
);

// Orientasi mengikuti manifest PWA; versionCode naik di setiap build CI.
patch(path.join(MAIN, "AndroidManifest.xml"), 'android:name=".MainActivity"', 'android:name=".MainActivity"\n            android:screenOrientation="portrait"');
const { version } = JSON.parse(fs.readFileSync(path.join(ROOT, "package.json"), "utf-8"));
const gradle = path.join(ANDROID, "app", "build.gradle");
patch(gradle, "versionCode 1", `versionCode ${process.env.GITHUB_RUN_NUMBER || 1}`);
patch(gradle, 'versionName "1.0"', `versionName "${version}"`);
console.log("[OK] Proyek Android siap di folder android/");
