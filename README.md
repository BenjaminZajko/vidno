# Vidno – webstránka

Provizórna stránka projektu športovej kamery, ktorá sama sleduje hru. Názov aj cena sú pracovné, kamera na obrázkoch je
3D návrh, nie hotový výrobok.

- `docs/` – hotová stránka (čisté HTML, CSS a JavaScript, bez knižníc), odtiaľto ju zverejňuje GitHub Pages;
  slovenská verzia je `docs/index.html`, anglická `docs/en/index.html`, obrázky, štýl a skript majú spoločné
- `blender/` – 3D model kamery a scéna s gólom, z ktorých sú vyrenderované obrázky a video

Otáčanie kamery je 216 vyrenderovaných snímok, ktoré sa prehrávajú podľa scrollovania. Pohyb hráčov a výrez obrazu v ukážke
gólu vychádzajú z dát, ktoré program získal zo skutočného zápasu; hráči sú anonymné figúrky.

```bash
python3 -m http.server 4173 --directory docs
```

Písmo: Mona Sans (SIL Open Font License, `docs/fonts/LICENSE.txt`).
