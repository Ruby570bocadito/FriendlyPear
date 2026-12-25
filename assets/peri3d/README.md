# Peri en 3D

Peri modelada desde cero con código: ni imágenes, ni escaneos, ni mallas generadas por IA. No sustituye todavía a las ilustraciones de `assets/peri/`; la app y la web no la usan.

| Archivo | Qué es |
|---|---|
| `peri.js` | El modelo (three.js 0.170): geometría, materiales, los nueve estados y su movimiento |
| `index.html` | Visor: girar, tocar, cambiar de estado, ver la malla |
| `peri.glb` | El mismo modelo exportado, con un clip en bucle de 4 s por estado, para Blender, Android, Unity o la web |
| `export.html` | Vuelve a crear `peri.glb` después de cambiar `peri.js` |

Para verlo: `python3 -m http.server` en esta carpeta y abrir `http://localhost:8000`.

Clips: `calm`, `listening`, `thinking`, `worried`, `protective`, `calling`, `waiting`, `happy`, `sleeping`.

En `peri.js`, `OUTLINE` es la silueta, `GREEN` los colores y `MOODS` las poses. El parpadeo va dentro de cada clip. Seguir el cursor y el salto al tocarla solo existen en `peri.js`.
