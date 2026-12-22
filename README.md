# Bătălia Navală Online 🚢🚗✈️

Joc de Bătălie Navală pentru 2 jucători, fiecare pe telefonul lui, sau împotriva calculatorului.

- Flotă: portavion, crucișător, distrugător, submarin, vedetă
- Sunete și animații (rachete, explozii, stropi)
- Conexiune directă între telefoane (WebRTC prin PeerJS), fără cont și fără server propriu

**Cum se joacă:** unul apasă „Creează joc online” și trimite linkul sau codul de 4 litere, celălalt intră cu codul.

## Grafică
- `assets/ships/*.glb` – navele 3D (portavion, crucișător, distrugător, submarin, vedetă) și racheta, modelate în Blender
- `assets/top/*.webp` – navele randate de sus (intacte și epave) pentru tablele de joc
- `assets/fx/*.webp` – animații foc, fum, explozie (benzi de cadre)
- `assets/ocean.webp` – textura de apă
- `blender/` – scripturile care generează toate fișierele de mai sus (`python3 ships.py`, `render.py`, `flipbooks.py`, `ocean.py`)
