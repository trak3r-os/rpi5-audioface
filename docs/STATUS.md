# Estado: 2026-12-27

## Actualización del 27 de diciembre: vídeo nuevo, caja en el repo y web en o3chords.com

- [repo] **Vídeo regenerado con las pantallas nuevas** (`tools/video/`), a petición del usuario: 1 min 43 s, 25 fps. Las pantallas las dibuja la interfaz de verdad (`screens.py`), no se imitan. Corregido lo que decía mal el anterior: 8 cables MIDI, escenas, nombres de los modos, soldadura y hosts probados. Salidas en `out/video/` (ignorado) y en la web (`media/`): MP4 1080p y 720p, WebM y subtítulos. Comprobados formato, duración, volumen máximo (−2,6 dB) y descodificación.
- [repo] **La caja impresa entra en el repo** (`hardware/enclosure/`): STL, fuente de OpenSCAD y README con tornillería, montaje, cables y lo que hay que medir antes. Es la v9 que tenía el usuario. Los once STL se volvieron a exportar desde la fuente y dan los mismos triángulos. **Nadie la ha impreso**, y varias medidas salen de fotos.
- [repo] **Guía de construcción** (`docs/build/`): lista de piezas que se puede marcar, impresión, montaje en ocho pasos con imagen, cableado, instalación y comprobación. Las imágenes son renders.
- [ext] **La web es ahora o3chords.com**, la portada común de tres proyectos (o3Chords, rpi-audio y zero-synth), a petición del usuario. Las páginas de rpi-audio están en `o3chords.com/rpi-audio/`, `/manual/` y `/build/`. Se generan aquí y se copian al repo `trak3r-os/o3chords-web`: `python3 tools/build-manual.py --site RUTA/o3chords-web/rpi-audio`. Esa orden no toca `media/` (vídeo) ni `case/` (renders), que solo están en el repo de la web. Subir a `main` de ese repo publica en un minuto. **Ya no hace falta encender GitHub Pages en este repo.**
- [repo] 637 tests pasan y 13 se saltan.
- **Sin comprobar:** nadie ha escuchado la música del vídeo; otros navegadores y un móvil de verdad; ningún cambio de hoy se ha instalado en la Pi (no hacía falta: el software de la Pi no ha cambiado).

## Actualización del 26 de diciembre: interfaz nueva de la pantalla

- [código] **Rediseño de la OLED** (`bridge/rpi-audio-ui/`), a petición del usuario («mucho más bonita, mejor, más simple»). En reposo, la escena, dos medidores grandes y una línea que dice qué pasa. Al tocar, un carrusel de siete sitios: Audio, Levels, Scenes, MIDI, Check, System y Power. Las conexiones se ven con su cable; Levels es un mezclador; Scenes, ocho pads; **Check** dice qué corta el sonido y ofrece el arreglo. Letra proporcional propia (`gfx.py`), `views.py` (qué se ve) separado de `render.py` (cómo se dibuja). Detalle en `docs/DISPLAY.md`.
- [código] Una revisión aparte encontró fallos que se corrigieron con su prueba: tras cortar una ruta a un ausente, otra pulsación actuaba sobre la fila de al lado; en modo host no se podía quitar el mute de la salida USB; enlazar un setup con una escena borraba lo guardado sin avisar; un error podía cerrarse sin haberse dibujado; «unplugged» en salidas solo silenciadas.
- [repo] 620 tests pasan y 13 se saltan (Python 3.12). 190 recorridos al azar por las pantallas en los tres modos, sin excepciones.
- [Pi] **Instalación durable hecha** (22:41–22:44), a petición del usuario: dos reinicios, con el host sin transmitir antes de cada uno (`host_playback_rate` y `host_capture_rate` a 0), y `tools/deploy.sh --enable --host akai-force --hat --read-only` en medio, con la raíz en ext4. Tras el segundo: raíz otra vez en `overlay`, `/boot/firmware` en solo lectura, `rpi-audio-ui`, `rpi-audiod`, `rpi-audio-gadget` y `rpi-audio-persist-restore` activos y sin reinicios, versión `0.1.0 (d206f56)`, el mismo `ui.py` que el repo, «display ready» en el log, escena 3 y 12 rutas intactas, y los ficheros de estado con los mismos hashes que antes. El gadget estaba «not attached»: la Force no estaba conectada.
- [Pi] `systemctl --failed` lista `systemd-remount-fs.service` («Remount Root and Kernel File Systems»). Motivo: intenta remontar `/`, y un overlay no admite cambios al remontar («overlay: No changes allowed in reconfigure»). La raíz está montada en lectura y escritura sobre RAM, y los servicios de audio y de la pantalla están activos.
- **Sin comprobar:** cómo se ve y se maneja en el panel físico (lo tiene que decir el usuario), los medidores con señal, y el sonido con la Force después de la reinstalación (no estaba conectada).
- [repo] **Manual ilustrado** (`docs/MANUAL.md`, `docs/manual/`) reescrito con las pantallas nuevas y regenerado con `tools/build-manual.py`. El vídeo de `tools/video/` se regeneró el 27 de diciembre.
- [repo] **Página web renovada**, a petición del usuario. Son dos páginas, cada una un solo fichero que funciona sin red: la portada (`docs/index.html`), con el panel manejable, y la guía (`docs/manual/index.html`), con buscador y capítulo marcado. Las plantillas están en `tools/manual/` y las genera `tools/build-manual.py`. El panel no imita la interfaz: `tools/ui-demo.py` ejecuta la de verdad contra un equipo inventado, gira y pulsa todo lo que se puede y guarda cada imagen y adónde lleva cada control (5.705 momentos, 295 KB); la página solo sigue ese grafo. Donde la demo no sigue (modo de audio, setups del host, conexiones de red) lo dice.
- [repo] README: cabecera y diagramas nuevos, y corregido lo que seguía diciendo Pi 4 y 4 cables MIDI (son 8, `config/gadget.env`).
- [repo] Comprobado en Chromium sin ventana: teclado, ratón, rueda, los cuatro recorridos guiados, sin errores de JavaScript ni desbordes entre 360 y 1440 px, en claro y en oscuro. 629 tests pasan y 13 se saltan. **Sin comprobar:** otros navegadores y un móvil de verdad.
- Publicada el 27 de diciembre en o3chords.com/rpi-audio, no en GitHub Pages.
- Herramientas: `tools/ui-shots.py DIR` dibuja todas las pantallas (`--tour`, las principales; `--status FICHERO`, con un estado real).

## Actualización del 26 de diciembre: sin audio por auriculares ni salida principal de la Force con la tarjeta rpi

- [Force] **Causa:** con MPC en la tarjeta `rpiaudio`, el códec interno (ADA2) queda sin uso. El add-on `mpc_internal_io` que lo puentea vivía en la SD de MockbaMod, que ya no se monta con la 3.11: sin él, ni auriculares ni salida principal.
- [Force] **Arreglo:** `rpi-audio-internal-io` instalado como addin de open-mpc (zip recompilado con `package.sh 1.0.1`; el de `dist/` del 30-oct era anterior al último cambio del código). `mpc_internal_io.conf`: `playback = 1:1, 2:2, 1:3, 2:4`, `capture = 1:1, 2:2` (la Pi reserva IN 1–2), `gain_db = -12`.
- [Force] **Tropiezo:** el instalador falló con «Read-only file system» al escribir el drop-in: tras el reinicio hay un segundo overlay de `/etc` en solo lectura (`/usr/lib/az0x/user-access/etc-overlay`) encima del escribible. Se editó el drop-in a mano en la capa escribible (`/data/system/etc/overlay/systemd/system/acvs.service.d/90-mpc-addins.conf`, copia `/tmp/90-mpc-addins.conf.orig` en la Force), `daemon-reload` y `restart acvs`. El `usb-audio` 1.2.1 se había instalado el 15-dic sin este problema: [?] si ese overlay se monta después de arrancar o solo tras un reinicio.
- [Force] **Comprobado tras el reinicio de MPC:** `LD_PRELOAD` de MPC lleva `usb-audio` y `rpi-audio-internal-io`; MPC abre y tiene en `RUNNING` ADA2 (4 canales, 44100 Hz, periodo 64, búfer 1024) y `rpiaudio` a la vez; MPC dice «26-in; 26-out; 128 sample buffer». [usuario] Confirmado a oído el 2026-12-26: «suena bien». La Force tiene la red inestable (resolución de `force.local` y SSH fallan a veces): reintentar.

## Actualización del 15 de diciembre: la Force con MPC 3.11 (sin MockbaMod), plugins en el SSD

- [Force] **MPC 3.11.0.12** (kernel `6.18.65-az01-2026-11-23-rt9`), actualizada por el usuario. **SSH como root funciona** (Developer Mode; `Enhancements.DeveloperPanel`/`VST2Support` a 1 en `MPC.settings`). La SD de MockbaMod (`/media/662522`) ya no está montada: no hay add-ons de MockbaMod, ni `mpc_internal_io`, ni MPC Remote.
- [Force] **`LD_PRELOAD` sí funciona en la 3.11, tras recargar systemd.** El add-in `usb-audio` de open-mpc (de octubre) seguía en `/data/mpc-addins/` con su drop-in `acvs.service.d/90-mpc-addins.conf`, pero systemd no lo veía (`DropInPaths` vacío): `/etc` es un overlay que se monta después de que systemd lea las units y la actualización se llevó la unit de recarga. Con `systemctl daemon-reload` y reiniciar `acvs` cargó (`LD_PRELOAD` en `/proc/<MPC>/environ`, `.so` en `maps`). Luego se reinstaló el add-in con el `install.sh` de su release 1.2.1 (la carpeta de octubre era la 1.0.0 y no traía instalador; `usbaudio.conf` intacto, mismo sha256): deja `mpc-addins-reload.service` en la raíz, que recarga systemd en cada arranque, y MPC cargó `libmpc_usb_audio.so` tras el reinicio. **Reiniciada la Force (2026-12-15 23:40): `mpc-addins-reload.service` recargó systemd en el arranque (`Result=success`), systemd vio el drop-in y MPC arrancó ya con `LD_PRELOAD` y la librería en `maps`, sin segundo reinicio.**
- [Force] **Remote Screen de Akai:** no se puede usar desde aquí. El servidor del puerto 80 (`az0x-webserver`) se empareja con un PIN en pantalla (`/api/*` da `notPaired`) y el protocolo del visor no está documentado; no responde un visor en 7447, 41401 ni 51000.
- [Force] **Open MPC Plugin Manager 2.4.0** instalado con su instalador oficial en `/sdcard/VST2 Plugins/` (la 3.10.1+ solo lista plugins de una carpeta `VST2 Plugins`; hubo que crearla). **No se ha abierto en una pista de la 3.11.**
- [Force] **Plugins:** borrados los 71 de `/data/Synths` y sus entradas de `MPC.settings` (copia local de las ROMs de JV-880 y Clementine-XT en `out/force-plugin-roms-2026-12-15.tgz`, y en la Force en `/data/plugin-roms-keep/`). Instalados **27 en `/media/AKAI_SSD/VST2 Plugins/`** con el `install.sh` de cada zip (hash del catálogo comprobado): 13 sintes, 13 efectos y MAKINA; las ROMs de Clementine-XT, repuestas. EffectWerk dice requerir MockbaMod. **El usuario confirma tras el reinicio de la Force que los plugins cargan y funcionan en MPC 3.11** (probados al oído/en pantalla por él; no se midió CPU ni se probó cada uno por separado aquí).
- [Force] **El SSD se monta `noexec`** (lo hace el demonio de montaje; MPC no lo remonta al arrancar): un `.so` del SSD da «failed to map segment». Con `mount -o remount,exec /media/AKAI_SSD` los `.so` se cargan. **Servicio `rpi-audio-ssd-exec`** (`tools/hosts/akai-force-ssd-exec/`): una unit en la raíz de la Force (`/usr/lib/systemd/system`, remontada rw un momento) y su script en `/data/rpi-audio-ssd-exec/`, que cada 5 s remonta con exec las unidades `noexec` de `/media` con carpeta `VST2 Plugins`. Probado: forzado a `noexec`, volvió a exec en < 7 s. `multi-user.target` lo arrastra. **Probado con un reinicio de la Force: el servicio arrancó solo, el SSD quedó en exec y un `.so` de MAKINA se cargó**; una actualización de firmware lo borra (`sh install.sh` otra vez). Desinstalar: `sh install.sh uninstall`.
- MAKINA: el `plugin-meta.xml` de su paquete escapa el apóstrofo como `&#x27;` y el instalador lo rechaza («0 by file, 1 by uid»); se instaló cambiando ese carácter en el paquete preparado y su línea del `SHA256SUMS`.
- [Pi] Sin cambios: este día no se tocó la Pi.

## Actualización del 11 de diciembre: hub USB, ZERO-OS y o3Chords; escena 3 con nombres

- [Pi, Force] **La Force no veía la Pi:** el cable de la Force estaba en un USB-A de la Pi (host con host: `usb 1-1 … error -71` en la Pi y nada en la Force). Con la Force en USB2 DATA del splitter y la Pi en DATA POWER, la Force la enumera a High-Speed (`2-1.1`) y MPC abre los dos sentidos (26 canales, 44,1 kHz).
- [Pi] **Hub USB 2.0 de 7 puertos** (2148:7022, dos hubs de 4 encadenados, *single-TT*, con alimentación propia) en el USB-A `1-1`. Detrás:
  - **o3Chords** (303a:4002): solo USB MIDI 1.0, sin audio. MIDI → puerto 4 del gadget.
  - **ZERO-OS Synth** (1d6b:0104, la Pi Zero de `zero-synth` en modo gadget): UAC2 estéreo 44,1 kHz y MIDI. Puente `synth_in`, MIDI → puerto 2. Su IN va a **−2265 ppm** (44 000 tramas/s), lo que encaja con que ZERO-OS no estaba reproduciendo en su gadget [est]; el puente lo compensa (27 resyncs al arrancar, luego 0). Su serie `000001` se descarta por genérico: se identifica por el puerto (`1-1.4.1`).
- [Pi] **GP-150 reconectada** en modo completo (6 in / 4 out, con MIDI) en el USB-A `3-1`; su MIDI queda `parked`: los 4 puertos del gadget están ocupados (control, ZERO-OS, Tracker, o3Chords).
- [Pi] A petición del usuario: nombres «ZERO-OS», «o3Chords» y «Mixer» (el mezclador tenía el nombre en la clave vieja de la Pi 4, que se borró); ruta **ZERO-OS → IN 15–16**; **escena 3 guardada** con las 9 rutas, los nombres y los puertos MIDI. Comprobado en JACK: IN 3–16 alimentadas como en el mapa de `docs/hosts/akai-force.md`. El perfil `akai-force` sigue «partial» solo por claves viejas de la Pi 4 (`usb-1-1.1.3.4-0d8c:0014`, `usb-1-2-08bb:2902`, MIDI `usb-1-2-0944:010f`).
- [Pi] El `f_midi` del kernel no permite nombrar los puertos (`iJack`): MPC sigue viendo «rpi-audio MIDI 1–4». Los nombres de canal de `f_uac2` son una sola cadena para todos los canales; MPC usa sus propios «Input N» [est].
- [Pi] Después, a petición del usuario: **IN 3–4 lleva la mezcla de todo lo de la Pi** (Tracker Master + Mixer + GP-150 1–2 + ZERO-OS; sin T1–T6, que ya van en el Master). Cada fuente sigue también en su par propio. Escena 3 guardada otra vez (12 rutas); conexiones comprobadas en JACK. Sin nivel por ruta: **sin medir si satura**.
- [Pi] **El Tracker solo se oía por un lado:** había vuelto a su mapa de fábrica (canal 1 = T1, solo a la izquierda; Master en 7–8), y la escena tomaba el Master de 1–2. Rutas cambiadas a ese mapa, que es el que trae tras cada reinicio: Master (7–8) → mezcla de IN 3–4, T1–T6 (1–6) → IN 9–14; retorno OUT 11–12 sin tocar. Medido con `jack_rec` (6 s): IN 3 y 4 iguales, pico −0,1 dBFS, RMS −15,6 dBFS, 1 muestra a ≥ −0,1 dBFS en la mezcla. **El Master del Tracker ya llega a −0,1 dBFS: sumado a lo demás va a saturar**; hay que bajarlo en el Tracker o bajar volúmenes. Escena 3 guardada.
- [Pi] **ZERO-OS no saca audio:** el stream UAC2 corre pero todo son ceros, también con una nota de prueba (`aplaymidi`, C4) antes y después de reiniciar la Pi Zero, y su IN sigue a −2265 ppm (44 000 tramas/s). Encaja con que el servicio de ZERO-OS no tiene abierto su PCM del gadget [est]. Desde la Pi no se puede entrar (en AUDIO no tiene red). Falta mirar su log (`journalctl -u zero-os`).
- [Pi] Al desenchufar la ZERO-OS, la GP-150 (aparcada) se quedó su puerto MIDI 2, como dice `docs/MIDI.md` («toma el cable de un endpoint ausente»). Vuelto a fijar con `rpi-audiod assign …/0 --midi 2`; la GP-150 vuelve a `parked`. `slots.json` guarda a las dos con el 2: puede repetirse. Escena 3 guardada.
- [Pi] **Causa del silencio de ZERO-OS** (entrando por SSH desde la Pi 5 por su USB Ethernet, `no3z@zerosynth`, IPv6 link-local en `usb0`, solo lectura): `/etc/zero-os/zero-os.env` (banco del 9 de diciembre) fija `ZERO_PCM=hw:CARD=Loopback,DEV=0`, así que en modo AUDIO el daemon toca en el Loopback (`peak=0.000` en su log) y no en `UAC2Gadget`. Arreglo: cambiar esa línea a `hw:CARD=UAC2Gadget,DEV=0` (sudo con contraseña: lo hace el usuario) y volver a AUDIO. Arreglo de fondo, en `zero-synth`: elegir el PCM según el modo USB.
- [Pi, Force] **MIDI:** `03eb9d0` (un puerto de un ausente no se reasigna; `assign … midi=K` quita ese puerto a los demás) y `cfa44d3` (`GADGET_MIDI_PORTS=8`). Desplegado con `--volatile` (la raíz es overlay: **se pierde al reiniciar la Pi**; falta el despliegue durable con `disable_overlayfs` + `deploy.sh --enable --host akai-force --hat --read-only`, dos reinicios, sin MPC transmitiendo). Un solo reinicio del gadget: la Force lo enumera de nuevo (`2-1.1`) con 8 puertos rawmidi. Fijados GP-150 → 5 y ZERO-OS → 2 (ausente, en Ethernet); escena 3 guardada. Tras el reinicio del gadget MPC quedó sin abrir el audio (`waiting`): hay que volver a elegir rpi-audio.
- [Pi] **Entradas reordenadas** (a petición del usuario: 3–4 para todo y el resto ordenado): IN 3–4 mezcla; 5–6 Tracker Master; 7–12 Tracker T1–T6; 13–14 GP-150; 15–16 Mixer; 17–18 ZERO-OS; 19–26 libres. Nombres de canal del Tracker (T1…T6, Master L/R), ZERO-OS (Synth L/R) y Mixer. 13 rutas en `slots.json` y en la escena 3. Comprobado en JACK con MPC transmitiendo otra vez: IN 3–16 como en el mapa; 17–18 vacías mientras ZERO-OS esté en modo Ethernet.
- [código] **Mapa del host** (`27a814d`): `hostmap.py` publica `host_map` en el estado (qué hay detrás de cada par de entradas y salidas del host y de cada cable MIDI, ausentes incluidos); `rpi-audiod map` lo imprime y la pantalla lo enseña en Connections → Host map. 558 tests pasan (Python 3.12). Desplegado (primero `--volatile`, luego durable).
- [Pi, Force] **Despliegue durable** de `00e9024` con MPC parado (tasas del host a 0): `disable_overlayfs` + reinicio, `deploy.sh --enable --host akai-force --hat --read-only` (reinicio del gadget con 8 cables) y segundo reinicio. Tras él: raíz `overlayroot`, versión `00e9024`, 8 cables MIDI, `rpi-audiod map` correcto, escena 3 intacta; la Force sin `EMI`/`disabled by hub`, con la Pi en `2-1.1` y 8 puertos. **Incidencia:** en el primer arranque corría el código viejo (4 cables, reasigna) y la GP-150 se quedó el cable 2 de ZERO-OS; vuelto a fijar (ZERO-OS 2, GP-150 5), escena 3 guardada y persistida. Lección: tras subir los cables, un arranque con el código viejo reparte de nuevo.
- [Pi] **ZERO-OS ya suena:** el usuario cambió `ZERO_PCM` a `hw:CARD=UAC2Gadget,DEV=0` en `/etc/zero-os/zero-os.env` de la Pi Zero (copia `.bak` al lado) y la pasó a AUDIO. En la Pi: vuelve en `1-1.4.1`, cable MIDI 2, deriva −3…+7 ppm (antes −2265); una nota C4 por `aplaymidi` da picos de −12,0 / −19,2 dBFS en `synth_in`. Arreglo de fondo pendiente en `zero-synth`: elegir el PCM según el modo USB (en modo Ethernet ahora no tiene tarjeta donde tocar).
- **Sin oír:** la mezcla de IN 3–4, ZERO-OS en IN 15–16, la GP-150 en IN 7–8 ni el MIDI de ZERO-OS/o3Chords en MPC.
- **Siguiente, si el usuario quiere:** `f_midi` parcheado con nombres de jack (primero contra el portátil); más puertos MIDI (`GADGET_MIDI_PORTS`, reenumera el gadget); que ZERO-OS anuncie un serie único (en `zero-synth`, fuera de este repo).

## Actualización del 20 de noviembre: el Tracker no se oía en la Force, y entradas nuevas

- [Pi] **Causa:** el Tracker arrancó en modo **STANDARD** (USB AUDIO Off: solo CDC + MIDI, `bcdDevice` 0.01, sin `stream0`), así que `rpi-audiod` no veía su audio. Con `usb mode audio` por la consola CDC (solo en ejecución, no toca la preferencia) volvió a enumerar en AUDIO (`bcdDevice` 1.01, perfil 8, 8 OUT / 2 IN) y los dos puentes nativos arrancaron. **Tras reiniciar el Tracker volverá a STANDARD** mientras su preferencia USB AUDIO siga en Off (Config → USB → On → F7 dos veces).
- [Pi] **Mapa de stems del Tracker** (en ejecución; tras reiniciar vuelve al de fábrica T1–T6 + Master en 7–8): S1–S2 = Master L/R, S3–S8 = T1–T6. Antes era S1–S6 vacíos y el Master en 7–8.
- [Pi] **Entradas de la Force, a petición del usuario** (`rpi-audiod route/unroute`, `routes` sin `waiting` y conexiones JACK comprobadas):

  | IN en MPC | Origen |
  |---|---|
  | 1–2 | entradas analógicas de la Force (`mpc_internal_io`) |
  | 3–4 | Tracker 1–2 (Master) |
  | 5–6 | mezclador (CODEC) |
  | 7–8 | GP-150 |
  | 9–14 | Tracker 3–8 (T1–T6) |

  El usuario escribió «4-5 mezclador, 5-6 GP150»; se interpretó como 5–6 y 7–8. Siguen OUT 1–2 → pHAT y OUT 11–12 → Tracker.
- [Force] `mpc_internal_io.conf` de la SD de MockbaMod: `capture = 5:1, 6:2` → `1:1, 2:2` (copia `.bak-20261120` al lado). **No se aplica hasta reiniciar MPC.**
- [Pi] Guardado como **escena 3 «Force + Tracker»** (`preset save 3`; comprobadas las 8 rutas en el preset). Se recarga desde la pantalla (Scenes → 3 → Load), `rpi-audiod preset load 3` o Program Change 2 en el canal 16. La escena solo guarda lo de la Pi: no el modo USB ni el mapa de stems del Tracker, ni el `mpc_internal_io.conf` de la Force.
- [Pi] **Por defecto en esta Pi:** perfil de usuario `akai-force` en `/var/lib/rpi-audio/hosts.json` (tapa al de `hosts.d`) con `preset=3`, `reserve_in=1,2` y `reserve_out=1,2`, y seleccionado (`host akai-force`). Como `[host] profile = "akai-force"`, también `host default` carga la escena 3. Al reservar IN 1–2, el canal preferido del mezclador pasó de 1 a 5; la escena se volvió a guardar (`active_scene.modified` false) y las 8 rutas quedan sin `waiting`. El perfil sale **«partial»** por entradas viejas que arrastra la escena: `usb-1-1.1.3.4-0d8c:0014` y `usb-1-2-08bb:2902` (de la Pi 4) y el MIDI de la GP-150 (en modo legacy no lo tiene). No afecta al audio. El `akai-force.toml` del repo no cambia (sigue en 25/26).
- **Sin oír ni medir con señal:** los 8 canales del Tracker dan −90 dBFS en JACK (el Tracker parecía parado). Falta ver el Tracker en los medidores de MPC (IN 3–4) y las entradas analógicas en IN 1–2 tras reiniciar MPC.

## Actualización del 18 de noviembre: con la Force y el Tracker

- [Pi] Tras el reinicio con la configuración durable, los puentes del gadget arrancan con `--margin-us 1000` (envío) y `500` (retorno); jackd `-p 64 -n 3`.
- [Pi, Force] **Tracker → Force:** `track3r_in` 7/8 → `usb_host_out` 13/14 (Input 13,14 en MPC). Pico −6,8 dBFS en JACK y −6,62 dB en el medidor de MPC, sin clips.
- [Pi, Force] **Ida y vuelta con la música del Tracker:** **593,7 tramas = 12,37 ms** (correlación, rho 0,998, sin deriva, ganancia unidad). Confirma los 12,4 ms de `jack_iodelay` del 17.
- [Pi] **Soak de 15 min:** 0 resyncs y 0 xruns nuevos en los cinco puentes; contadores de sesión quietos (5 resyncs y 3 xruns, del arranque). Solo 15 min.
- [est] Tracker → MPC ≈ 8 ms más lo que añada el Tracker [?]. Mejoras por orden: buffer de MPC a 64 (necesita el add-on `customBufferSize`, no se cambia desde MPC Remote), `track3r_in` a 0,75 ms, JACK a 44,1 kHz, periodo 32, camino directo sin JACK.
- [ext, foros] MPC no parece tener un ajuste para declarar o compensar el retardo de entrada; sin comprobar en 3.9.1 [?].

[Sesión](hw/2026-11-18-rtl.md#con-la-force-y-el-tracker-23202337).


## Actualización del 17 de noviembre: latencia con la Force, y margen por sentido

- [Pi, Force] **Ida y vuelta medida con la Force:**
  - **12,44 ms** (596,6 tramas a 48 kHz, ±1 trama), con `jack_iodelay` de JACK a JACK en la Pi, a través de una pista de MPC en monitor (canal 25);
  - configuración: envío 1,0 ms, retorno 0,5 ms, jackd 64×3, buffer 128 en MPC;
  - la Pi declara 2,9 ms y el resto (9,5 ms) queda del lado de la Force y de las colas USB [est];
  - no incluye la conversión del pHAT.

  [Sesión](hw/2026-11-17-latency.md#ida-y-vuelta-con-la-force-1405).
- [Pi, Force] **Soak de 42 min con jackd a 64×3 y el margen del puente a 0,75 ms**, con `rpi-audio.d/zz-perf-trial.toml`, que es temporal y está en el overlay. 13 xruns y 7 resyncs en los primeros ~90 s tras reiniciar `rpi-audiod`. Después, 40 min con **0 xruns, 0 resyncs en IN y 2 en OUT**; uno coincide con `apt-daily-upgrade`. Buffer en 24–40 sobre 33, retraso dentro del ciclo de hasta 482 µs, 44–52 °C. No se ha escuchado ni medido la latencia con la Force. [Sesión](hw/2026-11-17-latency.md).
- [código] **Margen por sentido** (`10c8ac1`): `[usb] host_margin_send_ms` (Pi → host) y `host_margin_return_ms` (host → Pi); los dos toman `host_margin_ms` por defecto. En envío el retraso del ciclo se come el margen; en retorno, no.
- [código] **`install.sh` enmascara los timers diarios de apt** al habilitar las units (`c4f8aaa`); `--uninstall` los desenmascara. La actualización pasa a hacerse a mano. La suite pasa con Python 3.12 (545 pasan, 13 se saltan).
- [Pi, Force] **Desplegado `c4f8aaa` con `--volatile`** (en el overlay: se pierde al reiniciar). **Segunda prueba de 42 min: envío a 1,0 ms, retorno a 0,5 ms, jackd 64×3.**
  - Retorno: 0 resyncs; buffer con mínimo 9 de 22.
  - Envío: 5 resyncs, todos en los primeros 5 min; luego, ninguno en 37 min.
  - Xruns: 16 en los primeros 5 min; luego, 0.
  - El margen total del puente queda en 1,5 ms; antes eran 3,0. No se ha escuchado ni medido la latencia real con la Force.
- [código] **Puentes de dispositivo nativos** (`2292486`): `[bridge] mode = "native"` usa `rpi-audio-hostbridge` en vez de zita para el Tracker, el mezclador y la GP-150, con `margin_in_ms` y `margin_out_ms`. Por defecto sigue `zita`. `hostbridge.c` abre ahora los dispositivos con periodos ALSA de ~1 ms: con periodos de 128, snd-usb-audio movía el buffer de reproducción a saltos de 128 tramas.
- [Pi] **Probado en la Pi con la Force conectada** (overlay): con entrada 1,0 / salida 2,0, las entradas declaran 80–83 tramas frente a 160–185 de zita 64×2 (**~1,7–2,1 ms menos**), y la salida del Tracker 128 frente a 185 (~1,2 ms menos). En 10 min, resyncs solo en el primer minuto y luego 0 resyncs y 0 xruns. Con salida a 1,5 ms, la del Tracker da resyncs cada 1–2 min. No se ha escuchado. [Sesión](hw/2026-11-17-latency.md#puentes-de-dispositivo-nativos-14301515).
- [Pi] **Soak de 60 min de los puentes nativos de dispositivo** (entrada 1,0 / salida 2,0): tras un corte a las 15:34:50, **47 min con 0 resyncs y 0 xruns** en los cuatro puentes; buffer mínimo 23–33 por puente, 49 °C. Los fallos anteriores son de los clientes de prueba (`jack_iodelay`) y del corte. [Sesión](hw/2026-11-17-latency.md#soak-de-los-puentes-nativos-de-dispositivo-15221622-60-min).
- [Pi] **Hallazgo: cortes de 2 s por el pHAT.** Dos veces (15:22:58 y 15:34:50) el DMA del I2S del pHAT da `Bad descriptor` y jackd se queda 2 s sin reloj (`ALSA: poll time out`): se para todo el grafo y todos los puentes hacen resync. Las dos veces coinciden con una enumeración del gadget por la Force y con manipular cables; causa sin confirmar [?].
- [Pi, usuario] **pHAT → mezclador → `codec_in` sin medir:** el tono no llega al mezclador y con auriculares en el pHAT no se oye nada; parece mal asentado o en mute (XSMT). En la Pi 5 nunca se ha oído. Una lectura de 584 tramas era ruido de masa (peine de 750 Hz = 48000/64), no el tono. [Sesión](hw/2026-11-17-latency.md#phat--mezclador--codec_in-15201545-sin-medida). Repetido el 2026-11-18 tras reasentarlo: sigue sin llegar el tono, solo el peine de 750 Hz, que sube 11 dB con el cliente tocando. Era el cableado: recolocado, la ida y vuelta pHAT → mezclador → `codec_in` mide 412,5 tramas = 8,59 ms o 476 tramas = 9,93 ms (`jack_iodelay`, jackd `-p 64 -n 3`, puente `codec_in` a 1000 µs, nivel limpio a −21 dB). El salto de un periodo de JACK sigue a una resincronización del puente `codec_in`. [Sesión](hw/2026-11-18-rtl.md).
- [código] **Puentes de dispositivo nativos por defecto** (decisión del usuario, tras el soak y sin escucharlos todavía): `[bridge] mode` vale `"native"` con entrada 1,0 ms y salida 2,0 ms; `margin_ms` fija los dos; `mode = "zita"` vuelve a zita, y zita se sigue usando si `rpi-audio-hostbridge` no está compilado. README, MANUAL y OUTPUTS al día.
- **Siguiente:**
  - Vigilar si vuelven los `Bad descriptor` del DMA del pHAT. (La ida y vuelta pHAT → `codec_in` ya está medida, 2026-11-18, y anotada en el README.)
  - ~~Ida y vuelta con la Force y los puentes nativos de dispositivo.~~ Hecho el 2026-11-18 [Pi, Force]: pHAT → mezclador → `codec_in` → MPC (monitor In, buffer 128, 44,1 kHz) → Pi: **1087,2 tramas = 22,65 ms**; la parte USB + MPC es ~12,7 ms [est]. [Sesión](hw/2026-11-18-rtl.md#ida-y-vuelta-analógica-con-la-force-22482253).
  - Probar el buffer de MPC a 64 (ahorraría ~2,9 ms) [est]. En 3.9.1 solo con el add-on `customBufferSize` de MockbaMod: activarlo en la SD (`manage.sh ENABLE`, ahora configurado a 96 e inactivo) y reiniciar MPC. Queda pendiente de que el usuario lo autorice.
  - ~~Hacer durable la configuración (envío 1,0 / retorno 0,5 / jackd 64).~~ Hecho el 2026-11-18 [Pi]: en `10-local-tuning.toml`, desplegado `3c48e46` con `--read-only` y comprobado tras reiniciar (jackd `-p 64 -n 3`, márgenes en la configuración efectiva). Visto con la Force el mismo día: puentes del gadget a 1000/500 µs y soak de 15 min limpio. [Sesión](hw/2026-11-18-rtl.md#con-la-force-y-el-tracker-23202337).
  - Aclarar la ráfaga del arranque: muestrear sin abrir una sesión SSH por muestra.
  - Escuchar los puentes de dispositivo nativos (ya son el modo por defecto): clics o cortes en el Tracker, el mezclador y la GP-150.

## Actualización del 16 de noviembre: el puente nativo con la Force, y rutas nuevas

- [Pi, Force] **Visto el puente nativo por defecto con la Force:** 26/26 a 44,1 kHz, «native bridge running» en los dos sentidos, buffer 59–72 sobre 66, ±50–100 ppm. MPC 3.9.1.2 abrió rpi-audio a las 14:48 (26 in/26 out, buffer 128) y sigue sin errores de audio en su log ~3 h después. En la Pi: 8 xruns y 2+1 resyncs a las 14:53:58 (5 min tras arrancar) y 1 resync por sentido a las 17:35:31, de causa desconocida.
- [Pi] **Hallazgo:** `gp150_out` (zita-j2a, `-p 64 -n 2`) entraba en «excessive timing errors, waiting 10 seconds» cada ~10 s desde el 15/11 a las 16:33: más de 2200 avisos, la salida a la GP-150 se cortaba. Sin causa confirmada; la sospecha es el periodo 64×2. Ya no se usa: el usuario no quiere salida a la GP-150. La entrada (`gp150_in`) iba bien.
- [Pi] La GP-150 está en modo legacy (2 in / 2 out, sin MIDI visible). El mezclador (08bb:2902, sin serie) pasó al puerto 3-2 y se quedó sin rutas.
- [Pi] **Rutas nuevas, a petición del usuario** (`rpi-audiod route/unroute`): a la Force, mezclador → IN 1–2, GP-150 → IN 3–4, Tracker → IN 15–22; desde la Force, OUT 1–2 (master) → pHAT DAC y OUT 11–12 → Tracker. Fuera: las salidas a la GP-150 y al mezclador, los pares 2–3 de la GP-150 y el Tracker → pHAT directo. Comprobado en `status.json` y en el log de conexiones; **no se ha escuchado** ni medido con tonos.
- [Pi, Force] **Después, a petición del usuario:** el Tracker pasa a IN 7–14 (pares 4–7) y las entradas propias de la Force a IN 5–6. En la Pi, IN 5–6 queda sin ruta. En la Force, `mpc_internal_io.conf` de la SD de MockbaMod pasa de `capture = 25:1, 26:2` a `5:1, 6:2` (copia `.bak-20261116` al lado). El add-on lee el fichero al cargar MPC: **no se aplica hasta reiniciar MPC**, cosa que hace el usuario. El valor por defecto del repo sigue en 25/26.

## Actualización del 14 de noviembre: el puente nativo, por defecto

- [código] `[usb] host_bridge` vale `"native"` por defecto (`6660350`): en Hub, el gadget se puentea con `rpi-audio-hostbridge`. `host_bridge = "zita"` vuelve a zita, y zita se sigue usando si el programa no está compilado. Tests nuevos de las dos cosas; la suite pasa (543, Python 3.12).
- [Pi] Desplegado. Se quitó `rpi-audio.d/zz-force-test.toml`, que forzaba el nativo: el `rpi-audiod` instalado elige `native` por defecto, el puente se compiló y no hay avisos de vuelta a zita.
- **Sin ver todavía:** el puente nativo en marcha con esta configuración. La Force no transmitía al desplegar (gadget `waiting`, `Capture Rate` 0). Al volver a conectarla, `rpi-audiod status` debe mostrar «native bridge running» en los dos sentidos.

## Actualización del 13 de noviembre: pruebas de rendimiento con ventilador

- [Pi] **La Pi 5 tiene ventilador.** Soak de 62 min con la Force, el puente nativo (1,5 ms), el Tracker a 8 canales y el mezclador en dúplex: **49–53 °C** (antes, 72–81 °C), sin recorte de frecuencia, **0 xruns, 0 resyncs** y 0 errores en 60 s de usbmon. MPC no cerró el stream (visto desde la Pi). Queda hecho el soak pendiente del puente nativo con la Force.
- [Pi] 10 min con los 4 núcleos cargados (CPU y copias de memoria, `nice 19`): máximo 67,5 °C, 0 xruns, 0 resyncs; el retraso dentro del ciclo llega a 734 µs de 2,7 ms.
- [Pi, código] **Arreglado: presupuesto USB por puerto raíz, no por bus** (`2ba1f27`, desplegado). En la Pi 5 el mezclador y el Tracker están en los dos puertos raíz del mismo controlador del RP1. Sumaban 1108 B en el bus 1 y el Tracker se quedaba esperando, aunque el RP1 los lleva sin un paquete malo. `status.json` pasa de `usb_buses` a `usb_ports`.
- [Pi] Los ajustes de periodo de esta Pi van ahora en `/etc/rpi-audio/rpi-audio.d/10-local-tuning.toml`, que `deploy.sh` no sobrescribe.
- [Pi] Pruebas cortas de latencia: jackd del pHAT a 64×3 da 0 xruns en 3 min (sin ventilador, +8 en 2 min). El margen del puente a 0,75 ms da 0 resyncs en 10,5 min con la Force. Falta un soak de cada uno; la Pi queda en 128×3 y 1,5 ms.
- [?] Abierto: algunos reinicios de `rpi-audiod` dan 1–2 resyncs, y una vez 2 xruns, a los ~10 s de arrancar (3 de 6). Solo pasa al arrancar.
- La suite pasa entera con Python 3.12: 541 pasan, 13 se saltan.
- La Pi queda en Hub con el puente nativo (`rpi-audio.d/zz-force-test.toml`), margen 1,5 ms, jackd 128×3 y puentes de dispositivo 64×2.
- **Falta:** la vista de MPC (sin `FORCE_PASS` en esta sesión); medir latencia con la Force; decidir si el puente nativo pasa a ser el de por defecto.

[Sesión](hw/2026-11-13-perf-fan.md).

## Actualización del 11 de noviembre (tarde): puente nativo medido con el portátil, y F5

- [Pi] **Puente nativo frente a zita, con el portátil como host:** con el margen por defecto (1,5 ms), la parte de la Pi en el viaje de ida y vuelta queda en una mediana de **6,5 ms frente a 11,7 ms de zita** (aperturas; 8,6 frente a 14,8 por el otro método). Es decir, **5–6 ms menos**, y unos 1,5–3 ms por encima del modo host. Deriva dentro de una medida: 3 tramas, frente a 84 de zita. CPU: **5,8 % de un núcleo frente a 22,4 %**. Integridad: los 26 canales a −12,0/−12,1 dBFS, en orden y sin glitches; 0 resyncs en 5 min. Con márgenes por debajo de 1,5 ms hay resyncs, de causa desconocida. Valores absolutos ±2 ms (portátil sin tiempo real). [Sesión](hw/2026-11-11-native-bridge.md).
- [ext, Pi] **Hallazgo:** sin un PCM de reproducción abierto en la Pi, el IN del gadget va a 44 000 tramas/s, no a 44 100. Por eso el viaje de ida y vuelta varía en cada apertura, con zita y con cualquier puente. No son los remuestreadores de zita, como se dijo el 2026-11-08. Está en `PLAN.md` §1.
- [Pi] Corregido y desplegado: el puente anuncia su latencia a JACK (107/104 tramas) desde la callback de latencia, y ya no se pierde al cambiar el grafo.
- [Pi] **F5, la parte que va por defecto, desplegada:** `rpi-audiod.service` con `Type=notify` y `WatchdogSec=30s`. Sigue en marcha pasados 30 s, sin reinicios, y con el proceso congelado (`kill -STOP`) systemd lo reinicia a los 30 s sin tocar el gadget. El watchdog hardware ya lo arma Raspberry Pi OS (`RuntimeWatchdogSec=1min`). La raíz de solo lectura (`--read-only`) y `--hw-watchdog` están implementados y probados en tests, pero **no se han aplicado**: cambian el arranque. [F5](hw/2026-11-11-f5-appliance.md).
- La Pi queda en Hub con zita, su configuración por defecto, sin el fichero de banco.
- **Falta:** todo con la Force; un soak de 60 min con el puente nativo, con ventilador (sin él, 72–76 °C sin la Force, y la Pi 5 recorta a 80 °C); la lista de comprobación en hardware de `--read-only`.

## Actualización del 11 de noviembre: puente nativo del gadget (sin medir con un host)

- [código] **`rpi-audio-hostbridge`** (`bridge/audio/hostbridge.c` y `hostbridge_core.h`): puente propio entre el gadget y JACK para el modo Hub, en lugar de los dos zita. Trabaja dentro de la callback de JACK sobre el buffer ALSA del gadget (mmap), sin hilo ni cola propios. Se activa con `[usb] host_bridge = "native"`; **por defecto sigue zita**. Ajustes `host_margin_ms` (1,5) y `host_quality` (32). Descripción en [OUTPUTS.md](OUTPUTS.md#puente-nativo-del-gadget-por-defecto).
- [repo] Núcleo comprobado en el portátil con un banco fuera del repo: senoide remuestreada 44,1 ↔ 48 kHz con la relación variando, 85–100 dB de SNR con calidad 32; el lazo simulado con ±300 ppm, paquetes de 250 µs y 300 µs de retraso aleatorio mantiene el buffer en 60–72 tramas sobre 66. Suite: los mismos resultados antes y después del cambio.
- [Pi] Compilado en la Pi 5 en un directorio temporal (con las cabeceras de ALSA copiadas: **falta `libasound2-dev`**, que `install.sh` instala ahora). 26 canales con calidad 32: ~2 % de un núcleo por sentido. **Arranque contra el gadget real sin host transmitiendo**, con un jackd `dummy` privado: abre S16_LE, buffer 1024, acepta los umbrales y el silencio automático, registra los 26 puertos, espera (captura) o recorta (reproducción) y sale limpio con SIGINT. `rpi-audiod` no se tocó.
- **Sin probar:** nada con un host transmitiendo. Falta desplegar, activar `native`, y medir con el portátil (latencia con `jack_iodelay`, integridad con `tonecheck`) y con la Force (soak, resyncs, si MPC tolera la corrección de ritmo). No hay pruebas automáticas del puente todavía.

## Actualización del 7 de noviembre: Pi 5

- [Pi, repo] **La Pi 4 se ha cambiado por una Pi 5 (1 GB) con la misma SD.** Acceso: `no3z@raspberrypi.local` (Ethernet 192.168.1.109, Wi-Fi 192.168.2.34). Las IP de la Pi 4 ya no valen.
  - Al arrancar fallaba el gadget: el overlay `dwc2` estaba bajo `[pi4]`. Movido a `[all]` (copia `config.txt.rpi-audio-20261107-154340`) y reinicio. `install.sh` ahora mira solo las secciones de `config.txt` que aplican a la placa. `fs_isoc_pad` (solo VL805) sale de modules-load.
  - Tras reiniciar: UDC `1000480000.usb`, gadget, `rpi-audiod` (Hub sobre el pHAT), UI y CPU activos; `rpi-audiod doctor` correcto salvo «UDC not attached» (no hay host conectado).
  - **Sin probar en la Pi 5:** host (portátil, Force), dispositivos USB (Tracker, GP-150, mezclador), OLED/encoder a mano y el pHAT de oído. Los dispositivos sin serie cambian de clave de slot por la nueva topología USB.
  - **Alimentación:** la fuente se ve como 3 A, así que la Pi 5 limita los USB-A a 600 mA en total. No se ha tocado `usb_max_current_enable`.

  [Sesión](hw/2026-11-07-pi5-migration.md).
- [Pi, código] **Primera prueba con la Force en la Pi 5:** enumera y MPC abre a 44,1 kHz. Los puentes del gadget no abrían en modo Hub (`u_audio` exige ≥ 4 periodos y se pedían 3): arreglado a `-n 4` y desplegado. Rutas rehechas para la nueva clave del mezclador y para el Tracker (IN 15–22, OUT 11–12). **Tracker a 8 canales reproduciendo en el RP1: 0 errores en 60 s de usbmon** (en el VL805 perdía). El mezclador, movido al bus 1 (con la GP-150 en HS), ya va en los dos sentidos (IN 1–2, OUT 3–4); sin número de serie, su clave cambia con cada puerto y hay que rehacer sus rutas. I²C de la pantalla con timeouts y `eth0` sin portadora desde que se enchufó el Tracker. Falta confirmar de oído en MPC. [Sesión](hw/2026-11-07-pi5-migration.md#primera-sesión-con-la-force-21022115).

## Actualización del 4 de noviembre

- [Pi, código] **Pérdidas multicanal por el VL805: disparador encontrado.** Se pierde el TD siguiente cuando un paquete FS isócrono llena exactamente su TRB.
  - Con un snd-usb-audio de prueba que sube `wMaxPacketSize` del Tracker (+5 % a +50 %), y con él el TRB, las pérdidas pasan a **0** a 4, 6 y 8 canales. Los controles intercalados pierden 263–351 en ~20 s.
  - Un flujo vecino en el mismo TT (mezclador Burr-Brown o el retorno del Tracker) no cambia nada.
  - Cada caso se midió una vez, ~20 s. Falta una prueba larga y comprobar la integridad del audio.
  - **Basta con +1 byte**, y en 10 min a 8 y 10 canales: 0 pérdidas (control: 811 en 2 min).
  - **Arreglo solo en la Pi:** `tools/kernel/fs-isoc-pad/`, un módulo pequeño (GPL-2.0-or-later). Para dispositivos FS tras el VL805, suma 1 byte a `wMaxPacketSize` de los endpoints isócronos IN y reconfigura una vez.
    - Probado con `insmod` y el snd-usb-audio de serie: 0 pérdidas a 4, 8 y 10 canales. Tras `rmmod` vuelven.
    - **Instalado** por `tools/deploy.sh`: DKMS más `modules-load`, solo con VL805; idempotente.
    - En uso real con rpi-audiod, Tracker a 8 canales, paquete de 721: 0 malos en 20 s.
    - Falta un arranque en frío, una prueba con el Force y comprobar la integridad con una señal conocida.
  - Restaurado: el snd-usb-audio de serie, sin módulos de prueba.
  - Incidencia: un cambio directo 8 duplex → 4 out dejó el USB del Tracker colgado hasta apagarlo.
  - El Tracker está ahora directamente en el hub VIA, y la Pi en Wi-Fi (192.168.2.229).

  [Detalle](hw/2026-11-04-pi-usb-host.md#flujo-vecino-en-el-mismo-tt-y-trb-más-largo-que-el-paquete-noche).
- [Pi, usuario, repo] **Parámetros xHCI de prueba en el VL805: descartados.** Revisión de Fable y comprobación propia sobre las capturas: **cada pérdida sigue a un paquete de tamaño máximo (45 tramas)**, y solo con datos reales (parado = ceros = 0 pérdidas). Hay además completados retrasados un microframe, casi siempre en esos paquetes. Kernel 6.18.50 parcheado (tryboot, una vez) que declara al VL805 maxp/ESIT/avg mayores para FS isócrono IN tras TT. El controlador acepta los valores (comprobado en debugfs), pero **las pérdidas no cambian** (4 canales: 1014 → 1042/1034 con +17/+50 %). A 8 canales el VL805 no admite más de ~756 B. TTT no se probó. El prearmado en el Tracker ya había fallado en otra sesión, así que no es que el Tracker rearme tarde. Restaurado y verificado; Tracker en perfil 2, reproduciendo. [Detalle](hw/2026-11-04-pi-usb-host.md#patrón-de-pérdidas-y-parámetros-xhci-de-prueba-61850-parcheado).
- [Pi, usuario, repo] **Kernel 7.3.1 (tryboot) y A/B parado/reproduciendo:** 7.3.1 compilado y arrancado una vez en la Pi, sin tocar `config.txt`; no arregla nada (39 pérdidas a 8 canales reproduciendo, y rechaza 10). **Hallazgo: en el VL805 las pérdidas solo aparecen con el Tracker reproduciendo** (6.18, mismo hub: parado 0, reproduciendo 67). Por el xHCI interno reproduciendo hay 0. Hacen falta las dos condiciones a la vez; que parado signifique datos a cero se vio después (véase la línea anterior). Restaurado y verificado, sin ficheros de prueba. [Detalle](hw/2026-11-04-pi-usb-host.md#kernel-731-de-prueba-tryboot-y-ab-tracker-paradoen-reproducción).
- [Pi, código, ext] **Causa de las pérdidas en el VL805 identificada:** la traza xHCI (`tools/xhci-error-trace.sh`) muestra que cada paquete `-18`/0 B del Tracker a 8 canales es un **Missed Service Error del VL805**, uno a uno (148/148; 136/136 con y sin carga de memoria). No es un error de bus, de CPU, de memoria ni de cola. No hay firmware VL805 posterior a 138C0 ni quirk o parámetro que lo corrija. El USB-C de la Pi 4 no puede ser gadget y host a la vez. Por el xHCI interno, 8/10/11 canales van limpios. **A/B con el mismo hub Fresco: en el VL805, 40 pérdidas a 8 canales y 4 a 10; en el interno, 0.** El hub no lo arregla. Opciones: estéreo FS en el VL805, dispositivo HS (sin medir) o Pi 5/CM5 (sin probar). [Traza y conclusión](hw/2026-11-04-pi-usb-host.md#traza-en-el-vl805-el-controlador-declara-missed-service).
- [Pi, usuario, repo] **xHCI interno comprobado con otro hub:** Fresco Logic 1d5c:5012 Multi-TT por USB-C sí enumera el Tracker, firmware original y kernel sin cambiar. **8/10 canales: 59 978/59 999 paquetes sin errores en 3 × 20 s por perfil. Once canales: 60 004 paquetes sin errores en un minuto continuo**, sin descartes ni `missed` durante el flujo. **8 OUT / 2 IN dúplex con retorno de silencio**, ~20 s sin errores en captura/reproducción/feedback. Cambian controlador y hub; falta A/B con el mismo hub. **Restaurado arranque original**, usuario devuelve Tracker directo al USB-A azul; Master estéreo → DAC 100 %, servicios activos, **19 992 paquetes finales sin errores, descartes, missed ni xruns**. [Resultados y límite de usar USB-C como host/gadget](hw/2026-11-04-internal-xhci-tracker.md).
- [Pi, usuario, repo] **Ensayo USB-C autorizado, sin enumeración:** activado `otg_mode=1` por nueva opción de deploy con copia de reversión; tras reiniciar aparece xHCI interno `fe9c0000.xhci`, pero ningún Ugreen 20265 ni Tracker por splitter 8086 + adaptador USB-C/USB-A. No hay captura de audio del controlador interno. **Restaurado arranque idéntico y segundo reinicio**, gadget/audio/UI activos. De vuelta al USB-A azul, el Genesys/ASIX negocia también USB3: 8/10 canales siguen con **42/3 errores en ~20 s**. Final estéreo: **19 994 paquetes sin errores, descartes, missed ni xruns**, Master → DAC 100 %, v1.1.0 original. Suite **458 correctos, 13 omitidos**. [Ensayo y límites](hw/2026-11-04-pi-usb-host.md#ensayo-autorizado-con-el-xhci-interno-sin-enumeración).
- [Pi, ext, usuario, repo] **Alternativa USB-C contrastada:** `otg_mode=1` permite probar el xHCI interno, pero ocuparía el puerto actualmente usado por el gadget UAC2/MIDI hacia la Force. Preparado borrador local, sin aplicarlo ni reiniciar. **El splitter 8086 ya documentado no lleva VBUS en USB2 DATA; el Tracker no se enciende ahí y el modo host no lo remedia.** Hace falta resolver la conexión/alimentación física antes. Tracker anuncia solo 44,1 kHz. Reanálisis usbmon: errores individuales `-18`/0 B y URB global 0; la incidencia bulk #7737 no demuestra la misma causa. [Contraste y límites](hw/2026-11-04-pi-usb-host.md#contraste-de-la-propuesta-usb-c-con-xhci-interno).
- [Pi, usuario, repo] **Contraste con portátil y Genesys Multi-TT:** revisadas capturas ALSA de 60 s/perfil 2–10 OUT limpias en Intel xHCI (sin usbmon host; el contador de paquetes del informe es de preparados en el Tracker). En la Pi, con Genesys 05e3:0610 Multi-TT activo, siguen **54/5 pérdidas en ~20 s a 8/10 canales**. ALSA directa con las condiciones del portátil: **32/14997** en ~15 s; USB directo con libusb, sin ALSA/JACK y colas de 1/8/32 paquetes por transferencia: **29/25/32 errores** en ~15 s. VL805 000138c0 actualizado, ASPM desactivado, AER y throttling 0. No hay arreglo probado en el puente de audio; foco USB core/xHCI/VL805 e interoperabilidad. Estado final estéreo: **19996 paquetes sin errores, descartes ni xruns**. [Método, límites y corrección del supuesto límite de once canales](hw/2026-11-04-pi-usb-host.md).
- [Pi, unidad, repo] **Prototipo USB IN instalado y descartado como solución.** Imagen reproducible y revisada, 13 pruebas host dirigidas, 150 USB con sanitizadores, 20 target y 3 QEMU correctas; SRAM_U +1024 B dentro del presupuesto. En la unidad, doble prearmado sigue perdiendo **203/448/161/12 paquetes en ~20 s con 4/6/8/10 canales**. No demuestra mejora útil ni resuelve la causa. **Restaurada v1.1.0 (a3fe987526ec)** y Master estéreo → DAC al 100 %; comprobados **19 995 paquetes sin errores, descartes ni xruns adicionales** tras restaurar. Tracker 44,1 kHz, DAC Pi 48 kHz. [Prueba y límites](hw/2026-11-04-tracker-prearm-hardware.md).
- [Pi, repo] [Investigado el código USB del Tracker](hw/2026-11-04-tracker-usb-code.md). La causa sigue sin aislar entre host/hub/dispositivo; la nueva medida en cuatro canales pierde 139 intervalos en ~12 s, sin aumento de errores del controlador del Tracker y con ISR máximo 64,4 µs. Preparado [prototipo de dos paquetes IN prearmados](../tools/hosts/tracker-usb-prearm/README.md), 13 pruebas host correctas; el original falla el escenario nuevo de interrupción diferida. **No probado ni instalado en la unidad**: requiere gate de memoria/target y A/B real. La Pi vuelve al Master estéreo limpio.
- [Pi] **Matriz del Tracker completada:** 2 canales sin pérdidas; 4/6/8/10 dan 233/433/195/23 paquetes erróneos respectivamente en ~20 s; 11 se enumera pero el controlador rechaza abrirlo por ancho de banda (`-28`). Captura ALSA directa y buffer mayor tampoco limpian cuatro canales. Estéreo con retorno de silencio abierto: ~20 s sin errores en captura/reproducción/feedback. Confirmación final solo captura estéreo: **59 990 paquetes en ~60 s, cero errores USB, cero bloques descartados y cero xruns adicionales**. Queda Master estéreo → DAC, retorno cerrado sin rutas. Este es el máximo limpio comprobado hoy, no un límite teórico de dos canales. [Matriz y límites](hw/2026-11-04-tracker-matrix.md).
- [Pi, repo] Añadido **Status → WiFi** en el OLED, con conexión, red, IP y señal. Reutiliza la consulta en segundo plano de Connections. Instalado y comprobado en la Pi. **453 pruebas correctas, 13 omitidas**; flake8 y espacios correctos. [Sesión](hw/2026-11-04-tracker-lineout.md).
- [Pi, usuario] Tracker → LineOut del pHAT: faltaba la ruta del Master al DAC. Con ocho canales USB seguían los artefactos: 30 paquetes de captura erróneos en 3 s en dúplex y 55 en 6 s sin retorno. El tono directo por el DAC suena bien. **Estado final: Tracker en 2 OUT / 2 IN, captura estéreo → local-dac, retorno cerrado porque no tiene rutas; el usuario confirma «Suena limpio» y usbmon registra 0 errores en 4997 paquetes (~5 s).** El cambio de perfil es de ejecución, sin guardar el proyecto del Tracker; una carga de proyecto o reinicio puede reponer ocho canales. Sigue pendiente resolver el flujo de ocho canales; no se atribuye todavía al host o firmware. En Hub, los puentes de reproducción USB físicos se abren solo si alguna ruta los tiene como destino. [Pruebas y límites](hw/2026-11-04-tracker-lineout.md).
- [Pi, repo] Menú **Power → Shut down / Restart**, con confirmación que selecciona Cancel por defecto y bloqueo de órdenes repetidas mientras se tramita. Reiniciar conserva los ajustes. Privilegio limitado a los dos comandos exactos de systemctl, verificado con `sudo -l` sin ejecutarlos. **451 pruebas correctas, 13 omitidas**; instalado solo UI/permisos y manual actualizado. Audio conserva PID 305906. No se ha apagado ni reiniciado la Pi para probarlo; falta comprobar el ciclo completo. [Sesión](hw/2026-11-04-power-menu.md).
- [Pi, código, usuario] El usuario seguía viendo pausas durante el giro continuo. Capturadas ráfagas de errores I²C incluso en comandos de cuatro bytes mientras GPIO seguía leyendo. Con el encoder quieto, 450 cambios de prueba sin errores ni eventos GPIO. La selección pasa a flecha sobre negro y el driver transmite solo columnas modificadas: mover el cursor entre nombres cortos cambia dos bloques de cuatro bytes en vez de dos páginas de 128. Reintentos de 10–50 ms sin apagar/reinicializar el OLED ante errores de transferencia; invalidación de páginas parcialmente escritas. Tras instalar la última versión, el usuario confirma **«Smooth now»** girando con placa/cables quietos. No se da por resuelto el origen eléctrico/de driver de los fallos. [Sesión y límites](hw/2026-11-04-encoder-bus.md).
- [repo, Pi] **437 pruebas correctas, 13 omitidas**; 91 dirigidas UI/render/servicio, flake8 y espacios correctos. UI actualizada por `tools/deploy.sh --ui-only`, copia `/var/backups/rpi-audio-ui.twWwZ3/ui`. Audio conserva PID 305906; servicios activos y sin reinicios automáticos. Las notas siguientes conservan los resultados de sus revisiones originales.

## Conexión wifi actual (4 de noviembre)

- [Pi] Red `bender_5G`, IP **`192.168.2.229`**, nombre `raspberrypi.local`, usuario SSH `no3z`. Verificada la clave del host conocida por Ethernet. Ethernet está sin enlace en esta sesión.
- [Pi, código] En pantalla: **Status → WiFi** o **Connections → WiFi**. Muestra la dirección que tenga actualmente la Pi; DHCP puede cambiarla. Última lectura: conectada, señal 100 %.

## Actualización del 3 de noviembre

- OLED/encoder: errores I²C recientes en el journal (22:54:55 y 22:55:32), sin reinicios automáticos ni throttling. Todo el I²C pasa ahora a un trabajador con un único frame reemplazable y reconexión cada segundo; el bucle GPIO no espera al bus. Menú principal con primera fila negra, cabeceras oscuras y menos líneas decorativas/estado repetido. Instalado con `tools/deploy.sh --ui-only`, conservando el PID 305906 del audio. Prueba sintética en la Pi con OLED real bloqueado a propósito: 101 detents, mediana 1,990 ms/máximo 2,708 ms por iteración, solo dos frames enviados y último estado correcto. Falta valoración del encoder físico y confirmar el origen eléctrico/de driver de los errores. Detalle al final de [la sesión](hw/2026-11-03-oled-wifi.md).
- Pi 4 accesible por Ethernet `192.168.1.106` y wifi `192.168.2.229`, conectado a `bender_5G`. Zona `Europe/Madrid` y reloj sincronizado por NTP.
- OLED con Overview, indicadores, conexiones/mapas, medidores y salvapantallas Status. Perfiles de host con reservas, copia completa o enlace a escena; estado Ready/Partial/Error con motivos. Cuatro niveles independientes para DAC/envío USB/RTP/Link. Contadores e historial recogidos aunque el OLED duerma y conservados durante el mismo arranque. Sesión y copias previas: [2026-11-03-oled-wifi.md](hw/2026-11-03-oled-wifi.md).
- Verificación actual: 433 pruebas locales correctas, 13 omitidas por dependencias/entorno; flake8 de UI/pruebas modificadas, sintaxis de deploy.sh y espacios correctos. Las seis pruebas nativas de ganancia/observador/medidor y las cinco de red se ejecutaron en revisiones anteriores, sin cambios posteriores en su código nativo. Pruebas físicas Hub USB, Ableton Live y valoración del encoder pendientes.
- Última consulta: Hub con pHAT activo a 48 kHz, periodo 256 y buffer ALSA 768 frames; sin host USB ni fuentes USB físicas. Red de audio desactivada. Servicios de audio/UI activos, sin rearranques automáticos. Verificada conservación de sesión durante un reinicio controlado de rpi-audiod.
- [Manual ilustrado en inglés](MANUAL.md), [HTML](manual/index.html), [salidas y menús implementados](OUTPUTS.md) e [investigación de proyectos de red](NETWORK_RESEARCH.md). Modo Hub con DAC+USB+red, RTP/PCM con SDP por HTTP y Link Audio del SDK oficial. No se añaden módulos de kernel; recepción de red y AES67 completo quedan pendientes. Ver límites de pruebas físicas en OUTPUTS.md.
- Se mantiene el gadget en **26×26**, también al cambiar escenas, por indicación del usuario. El kernel actual no expone p_channels/c_channels; 32×32 requeriría trabajo independiente en el módulo. El manual añade [BOM y montaje](MANUAL.md#16-build-your-own-device), separando componentes comprobados, sustitutos sin probar y piezas cuyo modelo no está identificado.

El resto conserva las notas y resultados históricos, con sus fechas originales. La indicación antigua de wifi sin configurar queda sustituida por esta actualización.

## Resumen histórico del 30 de octubre (21:15)

**Fase:** F1 cumplida con la Force a 26×26 S16, **siempre que la Pi esté reproduciendo**. F2 en marcha:

- banco de JACK con dispositivos USB reales: `docs/hw/2026-10-29-f2-jack-bench.md` y `docs/hw/2026-10-29-f2-usb-devices.md`;
- **add-on de la Force** que le devuelve su audio interno junto a rpi-audio. Funciona e **instalado**: `docs/hw/2026-10-29-force-internal-io.md`;
- **`rpi-audiod` v1** (`bridge/rpi-audiod/`):
  - jackd ligado al stream del host, puentes zita por tarjeta USB y canales fijos por dispositivo;
  - presupuesto Full-Speed comprobado antes de abrir cada sentido, y perfiles opcionales en `config/devices.d/`;
  - **habilitado al arranque**: el gadget y `rpi-audiod` están arriba a los ~9 s;
  - **soak de 60 minutos con la Force: 0 xruns y 0 underflows**: `docs/hw/2026-10-30-rpi-audiod.md` y `docs/hw/2026-10-30-boot-soak.md`.

  Falta que el usuario lo confirme de oído, y probar el presupuesto con el Tracker.

F4 en marcha: **USB MIDI en el gadget** (4 puertos), MIDI de paso por dispositivo y mapa de control (SysEx de texto y CC), según `docs/MIDI.md`. Probado contra el portátil, y en la Force MPC abre el audio y se suscribe a los 4 puertos: `docs/hw/2026-10-30-f4-midi.md`.

## Estado ahora mismo

- **Causa de los paquetes vacíos encontrada y arreglada** (`docs/hw/2026-10-30-boot-soak.md`, sección 9): las respuestas SysEx de `rpi-audiod` salían de una vez y retrasaban el audio isócrono en el `dwc2`.
  - Ahora salen en trozos de 64 B cada 6 ms.
  - Con el panel abierto, 20 minutos sin un solo vacío de la Pi y un reinicio de MPC en 20 min, que no parece venir de la Pi.
  - `threadirqs` no hace falta.
- **Matriz de soaks acabada** (`docs/hw/2026-10-30-boot-soak.md`, sección 9):
  - el governor `performance` baja los paquetes IN vacíos de ~3–6 a ~1 por minuto, y los rearranques de MPC de uno cada pocos minutos a uno cada 10–20 minutos. Queda habilitado (`rpi-audio-cpu`);
  - `req_number` 8 no ayuda: vuelve a 4;
  - el `u_audio` parcheado no cambia los vacíos y está cargado hasta el próximo reinicio.
  - Lo siguiente serían `threadirqs` con afinidad de la IRQ del `dwc2`, o su DMA por descriptores. Tocan el arranque: necesitan el OK del usuario.
  - El incidente de los reenlaces del agente se arregló reiniciando la Pi (17:30). MPC refresca su lista de dispositivos al salir de Preferences y volver a entrar.
- **Reinicio de la Pi con la Force conectada:** el 2026-10-30 un reinicio con MPC transmitiendo tiró una vez todo el hub USB interno de la Force (`usb2-port1: disabled by hub (EMI?)`) y desmontó en sucio la SD de MockbaMod y AKAI_SSD. Con la mitigación de `rpi-audio-gadget down` (1f7a421), la parada del gadget y un reinicio completo con MPC transmitiendo salieron limpios (dos pruebas, con el SSD expulsado). La causa no está aislada; si vuelve a pasar, hay que reponer la regla. `docs/hw/2026-10-30-boot-soak.md`.
- **La Force:** `mpc_internal_io` está instalado en la SD de MockbaMod y se carga en cada arranque. La versión con el hilo de log (sin `fprintf` en el hilo de audio) se copió a la SD el 2026-10-31 (md5 26cc36ad): entra en el próximo reinicio de la Force. Hasta entonces sigue la anterior, que está en memoria. El `.conf` de la prueba de salidas se conservó.
  - **Ajustes temporales de la prueba de salidas:** MPC Out 1/2 → códec 1/2 y Out 3/4 → códec 3/4. Al acabar, volver a `mpc_internal_io.conf` del repo con `install.sh conf` y reiniciar la Force.
  - MPC arranca con su audio interno: hay que elegir rpi-audio tras cada arranque, a mano o con MPC Remote. MPC guarda "Internal" aunque se elija rpi-audio [Force] (`docs/hw/2026-10-30-boot-soak.md`, sección 5).
  - La carrera de `LD_PRELOAD` está arreglada en un arranque real: MidiLoop carga, 0 errores ACVX y el `midicheck` no reinicia MPC.
  - **Discos:** AKAI_SSD da limpio con `fsck.exfat -n`, pero sigue con la marca de sucio. La SD de MockbaMod dice 15,6 GB y el lector de la Force solo ve 4 GB: no hay que pasar de ~3,7 GB usados (ahora 1,1 GB).

  Para quitar el add-on: `install.sh disable` y reiniciar la Force.
- **La Pi:**
  - **gadget con MIDI:** `GADGET_MIDI_PORTS=4`. El puerto 1 es el de control y el GP-150 va al 2. Quitar el MIDI: `GADGET_MIDI_PORTS=0`, `deploy.sh` y un reinicio del gadget;
  - **`rpi-audiod` y el gadget están habilitados al arranque**; `rpi-audio-keepalive` está deshabilitado (`deploy.sh --enable --host akai-force`);
  - perfiles instalados en `/etc/rpi-audio/devices.d/`: el Tracker con track3r-os y el GP-150. Límite Full-Speed: 1099 B por bus;
  - el GP-150 tiene niveles guardados de la prueba de CC: captura 100 % y reproducción 80 %, los que ya tenía;
  - canales: mezclador (CODEC) a IN 1–2 y desde OUT 3–4; GP-150 (ahora 6/4 canales) a IN 3–8 y desde OUT 5–8. IN 25–26 están reservados para el add-on (`tools/hosts/akai-force.toml`);
  - volver al keepalive: `sudo systemctl start rpi-audio-keepalive` (para `rpi-audiod`). Para que dure tras reiniciar: `systemctl disable rpi-audiod` y `systemctl enable rpi-audio-keepalive`.
- **Pendiente del usuario:**
  - si quiere quitar la marca de sucio de AKAI_SSD y de la SD: `fsck.exfat -y` en un ordenador, con el volumen desmontado (la comprobación en solo lectura da AKAI_SSD limpio);
  - ¿suenan el mezclador y el GP-150 en MPC?
  - prueba de salidas: ¿por dónde salen en la Force Out 1/2 y Out 3/4?
  - ¿aparecen `rpi-audio MIDI 1–4` en Preferences → MIDI? Los pads, los botones y los Q-Links siguen respondiendo (confirmado);
  - el control desde MPC **ya está probado** de punta a punta con una pista MIDI y CC enviados por MPC Remote: silencio y nivel del GP-150 (`docs/hw/2026-10-30-boot-soak.md`, sección 7).
- **MPC Remote** está instalado en la Force y se maneja desde aquí por túnel (`docs/hosts/akai-force-remote.md`, `CLAUDE.md`, excepción 2).
- **Control desde el host (decidido con el usuario):** por USB y genérico, **no por red ni con un VST como base**. Hecho como función USB MIDI del gadget (`docs/MIDI.md`):
  - **órdenes de texto en SysEx:** `ping`, `status`, `assign`, `mute` y `volume`, con respuesta. Desde un host Linux: `tools/midictl.py`;
  - **CC en los canales 16 (IN) y 15 (OUT)** del puerto 1: nivel en 32+N y silencio en 64+N, siendo N el primer canal del dispositivo;
  - en MPC, el control irá por una pista MIDI o por Q-Links. Un VST instrumento sería solo una interfaz opcional, en `tools/hosts/`: MPC ignora el MIDI que sale de un plugin, pero el plugin puede abrir su propio puerto ALSA [ext] (sd88me, `docs/NOTES.md`). Lo instalaría el usuario.

## Hub autónomo con pantalla (2026-11-01)

Idea del usuario: la Pi como hub sin host (Tracker en "2 OUT / 2 IN", mezclador, GP-150, MIDI), con salida por el Tracker y por el pHAT DAC, controlada desde un OLED con encoder, y **sin perder** el modo con la Force.

- **Hecho y desplegado en la Pi 4 [Pi]** (detalle en `docs/hw/2026-11-01-hat-oled.md`):
  - **OLED SH1106 128×64 en 0x3C** funcionando, con el menú de `rpi-audio-ui.service` (habilitado, `deploy.sh --enable --hat`). Fuente 5×7, 21 columnas × 8 filas.
  - **encoder** mueve el cursor; **PUSH** y **BACK** funcionan. La pantalla se apaga a los 60 s sin tocar nada y el primer toque solo la enciende.
  - el pHAT DAC aparece como tarjeta ALSA `sndrpihifiberry` y un tono por ella termina bien; **no sé si se oye** [?].
- **Modo `standalone` (`docs/STANDALONE.md`):**
  - jackd con el pHAT como driver (solo reproducción) y sin esperar al host; el pHAT es un destino más de las rutas (`local-dac`). Con la Force no cambia nada: es `[engine] mode`, por defecto `host`.
  - **probado en la Pi [Pi]:** jackd arranca sobre `sndrpihifiberry` (48 kHz, 256×3) y el usuario dice que `route usb-mixer local-dac` hecho desde la pantalla suena por el pHAT ("funciona", 2026-11-01). Fue una prueba temporal (`systemd-run`, unit `sa-try`), con `rpi-audiod.service` parado; **no está instalado como modo permanente** (`deploy.sh --host standalone` lo haría y la Pi dejaría de servir a la Force hasta quitarlo).
  - **MIDI entre dispositivos** (`midiroute`/`midiunroute`, `bridge/rpi-audiod/midiroute.py`): suscripciones `aconnect` entre los puertos MIDI de dos dispositivos USB, en los dos modos, guardadas en `slots.json` (`midi_routes`) y en los presets. En standalone el servicio es dueño de todas las suscripciones entre dispositivos; con host solo de las que él hizo. Pantalla: menú MIDI. **Probado solo con el `World` falso**, no con dispositivos MIDI reales [?].
- **Hecho en el repo [repo]:**
  - **rutas dispositivo→dispositivo** (`bridge/rpi-audiod/routing.py`, comandos `route`/`unroute`, clave `routes` de `slots.json` y de los presets, campo `routes` del status, `docs/MIDI.md`). Son conexiones JACK entre los puentes, por pares estéreo, y no tocan las del gadget. Un dispositivo nunca se enruta a sí mismo. Sin nivel por ruta: JACK suma y los niveles son los del dispositivo (`volume`). **Nunca probadas con aparatos reales**, solo con el `World` falso de `tests/test_supervisor.py`.
  - **pantalla:** modelo (`ui.py`), driver SH1106 sin dependencias salvo smbus2 (`sh1106.py`), fuente y render, decodificador del encoder y botones (`inputs.py`), bucle del servicio (`uiservice.py`) y el programa `rpi-audio-ui`. Los comandos van por `rpi-audiod cmd TEXTO`. Ajustes en `[ui]` de `config/rpi-audio.toml`. El audio no depende de la pantalla. Simulador en `tools/ui-sim.py`, capturas de hardware con `tools/panel-test.py` y `tools/oled-test.py`.
  - `install.sh`/`deploy.sh --hat`: I2C, overlay del pHAT, `i2c-dev` al arrancar y el servicio de la pantalla (sus ficheros se instalan siempre, solo se habilita con `--hat`).
  - `pytest -q tests`: 276 pasan, `flake8` limpio.
- **Falta:**
  - **CONFIRM:** en GPIO 23 no llegaba (contacto intermitente). El 2026-11-02 el usuario movió CONFIRM al GPIO 5 (pin 29) y BACK al GPIO 6 (pin 31); por defecto en `inputs.PINS`. Sin confirmar que CONFIRM llegue [?].
  - **sentido del encoder:** la primera versión iba al revés; está corregido y el usuario no lo ha confirmado [?].
  - **el Tracker en 2/2:** consumo desde la Pi 4 (1,2 A en total en los USB-A), enumeración, y si su Master de 2 canales incluye el retorno (posible bucle si se enruta de vuelta) [?]. El usuario no tiene acceso al Tracker ahora.
- `deploy.sh`/`install.sh` reinician `rpi-audiod` (la Force oye un corte): no se despliega esto con ella transmitiendo.

## Hecho

- **Repo:** rama `main` en `github.com/trak3r-os/rpi5-audioface` (alias SSH `github-trak3r`), autor `trak3r-os` con el correo oculto de GitHub. `LICENSE` (GPL-3.0-or-later), `CLAUDE.md`, `.gitignore` (`out/`), `.flake8`.
- **Documentación:** `docs/PLAN.md` v2, `docs/hosts/akai-force.md` y las sesiones `docs/hw/2026-10-29-force-baseline.md`, `docs/hw/2026-10-29-f1-laptop.md` y `docs/hw/2026-10-29-f1-force.md`.
- **La Pi:**
  - sudo sin contraseña para `no3z`;
  - alimentación por el splitter (fuente → POWER, DATA POWER → Pi, USB2 DATA → host), `throttled=0x0`;
  - red por Ethernet en 192.168.1.106. La Pi 4 no tiene Wi-Fi configurada. Ojo: 192.168.2.154 es **otra** placa, una Pi 2 (`raspberrypi2`).
- **Gadget:**
  - `rpi-audio-gadget` instalado con `tools/deploy.sh` y **habilitado al arranque**, junto a `rpi-audiod` (`deploy.sh --enable`);
  - configuración actual: **26×26, 44100, S16, bint 2**, req 4, async.
- **Pruebas contra el portátil** (detalle en `docs/hw/2026-10-29-f1-laptop.md`), todas bit-transparentes:
  - **16×16 S32**: soak de 10 minutos en dúplex, OK;
  - **26×26 S16**: soak de 10 minutos en dúplex, OK, sin xruns;
  - **26×26 S32** (bint 1) solo aguanta con los procesos de la Pi en tiempo real, porque el buffer del gadget es de unos 14 ms.
- **Pruebas contra la Force** (detalle en `docs/hw/2026-10-29-f1-force.md`):
  - la enumera a High-Speed. MPC la abre a **26/26, S16, periodo 128**;
  - ida y vuelta a través de una pista de MPC con monitorización: orden de canales correcto en los dos sentidos y en los dos extremos (1–2 y 25–26); **10 y 30 minutos con 0 cortes (aceptación de F1 cumplida)**; ±1 LSB por la conversión de MPC;
  - 25 minutos de streaming sin errores de MPC mientras la Pi reproducía;
  - **arranque:** con la Pi encendida antes o a la vez, MPC abre rpi-audio solo al arrancar. Si la Pi desaparece con MPC en marcha (desconexión o reinicio de la Pi), MPC da error y hay que volver a elegirla en Preferences. La Pi está lista a los ~7 s de arrancar el kernel.
- **Investigación de la Force (MPC 3.9.1.2)** por otra sesión: ALSA, hilos, ADA2 y relojes, add-ons y proyectos, en `docs/hosts/akai-force.md`. Pendiente: medir la deriva entre ADA2 y el gadget.
- **Herramientas, todas usadas contra el hardware real:**
  - `pi-facts.sh`;
  - `deploy.sh`;
  - `soak.sh`: dúplex, `tonecheck` en los dos sentidos y tasa de interrupciones del dwc2;
  - `tonegen.py` y `tonecheck.py`: 12 tests con pytest, silencio inicial y final tolerado;
  - `hosts/akai-force-probe.sh`;
  - `gadget-watch.sh`: estado del UDC, ritmos, interrupciones y registros del dwc2 en la Pi. Con `PLAY=26:S16_LE`, reproduce en el gadget mientras el host transmite;
  - `hosts/akai-force-watch.sh`: estado y punteros de los streams de MPC, en solo lectura;
  - **`rpi-audio-keepalive.service`** (instalado, pero deshabilitado desde que `rpi-audiod` va al arranque): reproduce en el gadget mientras el host transmite, con FIFO 70 y un usuario dinámico. Ahora con `KEEPALIVE_SOURCE=silence`; para las pruebas de ida y vuelta, `tones`.

## Hechos que conviene recordar

- **No hay debug dinámico en el kernel:** los cortes se miden con `tonecheck`. [Pi]
- **La Pi solo puede reproducir cuando el host ya está transmitiendo**; si no, `aplay` falla con `Input/output error`. [Pi]
- **Con la Force, la Pi tiene que estar reproduciendo en el gadget siempre que el host transmite**, aunque sea silencio. Si no, el gadget envía 44.000 tramas/s en vez de 44.100, y MPC se reinicia o da "UNEXPECTED AUDIO ERROR" (`capture error -5`) y vuelve a su audio interno. Además, **MPC no tolera que el IN y el OUT vayan a ritmos distintos**: con −0,1 % en "Playback Pitch" reinicia cada ~3,6 s. Lo resuelve `rpi-audio-keepalive.service`. [Pi][Force]
- **Hay una actualización del bootloader disponible.** No se ha tocado: decisión del usuario. Leer la versión del VL805 necesita sudo (ya disponible). [Pi]
- **El splitter es el "USB-C/PWR Splitter" de 8086** (8086.net/p/usbcs). Según la tabla del fabricante [ext]:
  - **USB2 DATA** lleva D+, D−, masa y 5,1 kΩ en CC, pero **no VBUS**. Ni la Pi alimenta al host ni el host a la Pi.
  - **DATA POWER** lleva 5 V, D±, y 10 kΩ a 5 V en CC.
  - **POWER** lleva 5 V y 5,1 kΩ en CC.
  - **"5V"** es el jack de barril, que no se usa.

  Consecuencias:
  - el gadget debe declararse autoalimentado, y ya lo hace (`bmAttributes 0xC0`);
  - la Pi siempre ve VBUS (el de su fuente), así que **no puede detectar por VBUS que el host se ha ido**. El motor tiene que fiarse de "Capture/Playback Rate", no del estado del UDC;
  - Pi y host comparten masa, lo que puede dar lazos de masa en las salidas analógicas (el pHAT DAC).

- **Hechos de esta noche [Pi][Force]:**
  - `boot.sh` de MockbaMod lanza los add-ons en paralelo y se pisan la lista de `LD_PRELOAD`. El script del add-on espera 0,5 s y la reescribe limpia;
  - **jackd no sobrevive a que el host desaparezca**: el driver para, pero el proceso sigue vivo con el gadget abierto;
  - MPC arrancó dos veces con su audio interno, sin abrir rpi-audio. Está por ver si es porque la Pi no reproducía [?].

## Siguiente

Hecho el 2026-10-30 por la tarde, todo en `main` y en GitHub:
- **rpi-audio Panel** (VST2 para MPC, `tools/hosts/akai-force-panel/`): instalado en la Force con su instalador, en `/media/AKAI_SSD/Synths` (CLAUDE.md, excepción 3).
  - Se abre en MPC, conecta con la Pi y muestra dispositivos, nombres, niveles y presets.
  - MUTE, el selector de nombres, los presets y un fader llegan a `rpi-audiod`.
  - Detalle en `docs/hosts/akai-force-panel.md`.
- **`rpi-audiod`:**
  - nombres de dispositivo y de canal;
  - presets (8 huecos), con Program Change 0–7 en el canal 16;
  - los puentes paran con SIGINT: 0 xruns al desenchufar;
  - ya no anota cada `status`.
- **`install.sh`** en la raíz, para instalar desde un clon en la Pi; `tools/deploy.sh` lo usa por debajo (probado: despliega igual).
- **Docs en inglés para usuarios:** README con las líneas de instalación, `docs/MIDI.md` y las docs del panel y de MPC Remote.
- **La mitigación del incidente,** probada en la Force por `rpi-audio-7d`: limpia. Se quitó la regla.
- **La librería de sd88me, actualizada y sin tocar** (`adc48a3`, `tools/hosts/vendor/mpc-vst-plugins/`, `sync-mpc-vst-plugins.sh`), compartida por el panel y el add-on. El panel se reconstruyó sobre ella y se **reinstaló y probó en la Force**: pantalla, MUTE, presets, fader y cambios desde la Pi (`docs/hw/2026-10-30-boot-soak.md`, sección 8).
- **Zips al formato de sd88me, sin publicar:** `tools/hosts/akai-force-panel/package.sh` (catalog_check OK, 0 avisos) y `tools/hosts/akai-force-internal-io/package.sh VERSION` (addin; OK con 1 aviso, glibc 2.34). El zip del add-on solo se ha probado en simulación. README con las líneas para construirlos e instalarlos.

Datos de muestra en la Pi:
- nombres: CODEC = "Mixer", GP-150 = "Guitar Rig", con "Amp L" y "Amp R";
- presets 1 "Live" y 2 "Quiet" (GP-150 IN al 60 %).

MPC queda en rpi-audio, con un proyecto nuevo sin guardar: la pista Plugin 001 de la plantilla lleva el panel.

**En curso (17:00): matriz de soaks para el `-5`** (`docs/hw/2026-10-30-boot-soak.md`, sección 9). Capturas en `out/soak-*/` (usbmon de la Force por minuto, `minutes.txt` con el resumen de `tools/usbmon-check.py`):
- **A** (panel abierto, `aplaymidi` por respuesta, `ondemand`, req 4): ~6 paquetes IN vacíos por minuto y un rearranque de streams de MPC cada 2–5 min; ningún `-5` en 30 min.
- **B** (sin panel): **0 vacíos y 0 rearranques en 21 min**. El panel (o su tráfico MIDI) es el disparador.
- **C1** (panel, emisor MIDI persistente nuevo ya desplegado, 0.1.0): en marcha desde las 16:50.
- Faltan: **C2** (governor `performance`: `systemctl enable --now rpi-audio-cpu`), **D** (`GADGET_REQ_NUMBER=8`), **E** (parche de `u_audio`: `tools/kernel/u_audio/build.sh build` y `load`, hasta el siguiente reinicio; probar cambiando Internal → rpi-audio varias veces y reiniciando `rpi-audiod`).
- MPC queda en rpi-audio, proyecto nuevo sin guardar con la pista "Plugin 001" (panel) y "Audio 001".
- El add-on con el log en hilo propio está compilado pero **no instalado** en la Force (necesita reiniciar MPC).

Hecho también hoy por la tarde (todo en GitHub, CI verde): versión 0.1.0, `rpi-audiod doctor`, `rpi-audio-cpu.service`, `install.sh --tune-boot` (opt-in), parche de `u_audio` (sin cargar aún), 54 tests del supervisor y CI, emisor MIDI por raw MIDI (probado en la Force: el panel funciona), la reserva del presupuesto USB tras un crash.

Queda:
1. **Un `capture error -5` espontáneo** a los 20 minutos, con el panel abierto (`docs/hw/2026-10-30-boot-soak.md`, sección 8). Separar la causa: soak con el panel abierto y otro sin él.
2. **Catálogo de sd88me:** dos entradas (`kind: instrument` y `kind: addin`) con su `asset_pattern`. Necesitan zips publicados en una release, y el usuario no quiere release por ahora: no pedirla. El PR a sd88me es hacia fuera: preguntar antes.
3. **Panel, sin probar en la Force:** los Q-Links físicos, SAVE, "On project load", reabrir un proyecto guardado, y si los bloqueos de la restauración (3 s + 2 s) son adecuados.
4. **Proponer al usuario un `u_audio.ko` parcheado:** es la causa del `capture error -5` en la primera apertura y de los cortes al reiniciar `rpi-audiod`.
5. **MPC al arrancar** abre siempre su audio interno. Opción: elegir rpi-audio con MPC Remote al arrancar.
6. **Con el usuario:**
   - escuchar el mezclador y el GP-150;
   - por dónde salen Out 1/2 y 3/4, y después `install.sh conf` del add-on y reiniciar la Force;
   - con el Tracker, la aceptación de F4 y el presupuesto Full-Speed.
7. **Después:** F5, F1b, S32.

## Pruebas de tonos

- **En dúplex, lo normal:** `tools/soak.sh CANALES SEGUNDOS`.
- **Un solo sentido:** los comandos de abajo. El host (el portátil, tarjeta `rpiaudio`) abre primero; la tarjeta de la Pi es `UAC2Gadget`.

```sh
# Pi -> host
arecord -D hw:CARD=rpiaudio -t raw -f S32_LE -c C -r 44100 -d 40 | tools/tonecheck.py -c C --expect-order - &
sleep 1; ssh no3z@192.168.1.106 '/usr/local/lib/rpi-audio/tonegen.py -c C -s 30 | aplay -q -D hw:CARD=UAC2Gadget -t raw -f S32_LE -c C -r 44100'

# host -> Pi
tools/tonegen.py -c C -s 40 | aplay -q -D hw:CARD=rpiaudio -t raw -f S32_LE -c C -r 44100 &
sleep 2; ssh no3z@192.168.1.106 'arecord -q -D hw:CARD=UAC2Gadget -t raw -f S32_LE -c C -r 44100 -d 30' | tools/tonecheck.py -c C --expect-order -
```

`OK` significa orden correcto y 0 cortes. Nunca mezcles texto (por ejemplo, la salida de `amixer`) en la tubería de audio.
