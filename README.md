# In the dark

A gift page for two tickets to **Sabores y Sonidos del Mundo** at Teatro Ciego (Palermo, Buenos Aires), Saturday, December 26, 8:00 PM.

The page opens on a black screen. Five places come out of the shadows one after another, each with its own song:

| Scene | Monument | Song |
|---|---|---|
| Buenos Aires | Obelisco at night | Por una cabeza |
| Mexico | Pyramid of the Moon, Teotihuacán | Recuérdame |
| France | Eiffel Tower and the Seine | Le Festin |
| Brazil | Christ the Redeemer over Botafogo and Sugarloaf | Magalenha |
| Japan | Kiyomizu-dera and its pagoda | Cherry Blossoms |

The closing screen plays a synthesized phrase of Erik Satie's Gymnopédie No. 1 (public domain).

## Files

- `index.html`: the whole page (HTML, CSS and JavaScript, no build step).
- `*.mp4`: one 3D video per scene, rendered in Blender.
- `music/<scene>.mp3`: the chorus of each song, cut to the scene's length and leveled to -16 LUFS (Loudness Units relative to Full Scale).
- `blender/build_*.py`: the scripts that model, light and animate each scene. Run with the Blender Python module (`pip install bpy`), for example `python blender/build_brazil.py --anim --samples 10 --res 960x540`.
- `tools/analyze.py`, `tools/snap.py`: how each chorus was found (repetition plus loudness) and where the cut starts.

## Run it

On a computer, download the repository and double-click `index.html`. Keep the videos and the `music` folder next to it, because the page loads them from there. A local web server also works, for example `python -m http.server` and then http://localhost:8000.

The songs belong to their authors. This is a private, personal gift and is not for publication.
