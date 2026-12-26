# Simulador Superfuerza · Etapa 3: mundo abierto

Demo jugable para navegador móvil hecha con HTML, JavaScript y Three.js (WebGL 2). No necesita compilación.

## Probarla

Los módulos de JavaScript y los GLB no se cargan con doble clic (`file://`); hace falta un servidor:

```bash
python3 -m http.server 8000     # abrir http://localhost:8000
```

Con GitHub Pages activado queda en `https://prisjunior04.github.io/simulador-superfuerza/`.

| | Celular | Computadora |
|---|---|---|
| Moverse | Arrastrar en la mitad izquierda (poco = caminar, mucho = correr) | WASD o flechas, Shift = caminar |
| Cámara | Arrastrar en la mitad derecha | Arrastrar con el ratón |
| Saltar | Botón de las flechas (un salto por toque) | K |
| Carrera | Botón de doble flecha (se apaga sola al soltar el joystick) | E |
| Superfuerza | Botón del rayo (encender y apagar) | Q |
| Golpe | Botón del puño (pulsar seguido encadena directo, cruzado y ascendente) | Espacio o J |
| Elegir golpe | Mantener el puño abre el menú: **Golpe serio**, **Lluvia de puños** (2,4 s, se puede girar) o **Gancho arriba**. Deslizar hasta la opción y soltar, o soltar y tocarla | Mantener Espacio o J; 1, 2, 3 |
| Cámara lenta (mitad de velocidad) | Botón del reloj de arena (encender y apagar) | L |

- **Superfuerza**: con Carrera llega a 80 m/s (288 km/h); el salto sube unos 9 m, se dirige en el aire y cae con onda expansiva. Se puede apagar en cualquier momento. Mirando a un edificio cercano, el salto calcula solo la fuerza para caer en su azotea (hasta las torres más altas); con la palanca hacia atrás se cancela.
- **Ajustes**: sensibilidad de la cámara (se recuerda), sonido y **Calidad**: Alta, Rendimiento o Ligera. El juego nunca la baja solo; si va por debajo de 40 FPS durante unos segundos, lo sugiere.
- `?fps=1` muestra FPS, llamadas de dibujo, triángulos y piezas instanciadas visibles. `?calidad=rendimiento` (o `ligera`) fuerza el perfil.

- **Ajustes → Ir a** lleva a cualquier zona. También por dirección: `?ir=Puerto de Carga`.

## Mundo abierto

Un mapa continuo de 4 × 4 km que empieza en la plaza: casco antiguo, ensanche, centro financiero, barrio residencial, parque, paseo marítimo y playa, puerto, zona industrial al otro lado del río (tres puentes), campo de entrenamiento, bosque con lago, sierra con carretera hasta el observatorio, cabo con faro y colinas con molinos. 3 642 edificios y unos 23 500 árboles.

- Se puede andar por calles, laderas, puentes, rampas y azoteas. Al salir de un borde se cae. Con superfuerza se trepan pendientes mucho mayores y, a la carrera, se corre sobre el agua; si te paras en agua honda, vuelves al último suelo firme.
- El mapa se divide en sectores de 256 m que se cargan según la posición y la velocidad y se montan repartidos en varios fotogramas. Lo no cargado sigue viéndose como silueta.
- Los perfiles de calidad cambian radio de carga, detalle, hierba y sombras (`src/calidad.js`).
- `mundo.entidades(x, z, radio)` devuelve las piezas con choque alrededor de un punto; las usa la destrucción.

## Destrucción

Edificios, casas, torres, árboles, rocas, farolas, vehículos, mobiliario y pavimento se rompen con los puñetazos y la caída de superfuerza.

- **Preparado en Blender**: `12_fracturas.py` corta cada modelo en trozos irregulares (Voronoi) conservando forma, color y textura, con grosor de muro, forjados e interior de hormigón, ladrillo o madera. Un GLB por tipo en `assets/mundo/fracturas/`, que se carga al acercarse.
- **Golpe**: se busca el triángulo exacto que toca el puño. Desde ahí salen las grietas y el daño; se suelta lo que no aguanta y se desploma lo que queda sin apoyo. Un golpe normal deja una marca (varios en el mismo sitio sí rompen); con superfuerza abre un boquete. La lluvia de puños acumula muchos golpes pequeños y el golpe serio es el que más derrumba (`FUERZA` en `src/destruccion.js`).
- **Física** propia (`src/fisica.js`): solo existen los trozos sueltos, con caja, giro, rebote y rozamiento según el material; al quedarse quietos se duermen. Los trozos pesados dañan lo que golpean.
- **Restauración**: 60 s después del último impacto en esa sección (`RESTAURA` en `src/destruccion.js`), con 1 s de reconstrucción. Si el jugador está dentro, espera a que salga. Si el sector se descarga por lejanía, vuelve entero.
- **Límites por perfil** (`cuerpos` y `rotos` en `src/calidad.js`): trozos en movimiento y objetos rotos a la vez. Si se pasa, se restaura antes el objeto roto más lejano.
- Las resistencias por material están en `MAT` (`src/destruccion.js`); densidad, rebote y rozamiento en `MATERIAL` (`src/fisica.js`).

## Archivos

```
index.html, css/            página e interfaz mínima
src/main.js                 arranque y bucle
src/materiales.js           sombreado anime: héroe, contorno, cara, escenario, follaje, cielo
src/heroe.js                modelo, expresiones, muelles de faja y coleta
src/movimiento.js           aceleración, giro, gravedad, colisiones y elección de animación
src/pies.js                 pies clavados al suelo y ajuste a los bordillos
src/golpe.js                puñetazos: efectos en cada momento (carga, salida, impacto, pausa), encadenado, ráfaga y golpe final
src/punos.js                los puños múltiples de la ráfaga (copias instanciadas del brazo del héroe)
herramientas/azoteas.mjs    completa la colisión de las azoteas en mundo.json; repetir tras blender/11_mundo.py
src/destruccion.js          daño, derrumbes, cráteres y restauración a los 60 s
src/roto.js                 carga y dibujo de los modelos fracturados
src/fisica.js               cuerpos rígidos de los escombros
src/efectos.js              humo, ondas, trazos, grietas, escombros (reservas fijas)
src/objetos.js              bloques, cajas, barriles y conos: empuje y rotura
src/mundo.js                sectores, nivel de detalle, consultas de suelo y de sol
src/terreno.js              relieve, mar, lago e hierba
src/modulos.js, mundo_mat.js  biblioteca de módulos instanciados y sus materiales
src/colision.js             cajas, tejados, rampas y círculos en una rejilla
src/sombra_mundo.js         sombras fijas del mundo, cerca y lejos
src/escena.js, lod.js       plaza, sombra, colisiones, mallas ligeras
src/instancias.js           árboles, farolas, bancos, y demás piezas de la plaza: instancias, recorte por cámara y nivel de detalle
src/contacto.js             sombra de contacto del héroe y de los objetos móviles
src/camara.js, controles.js, sonido.js, calidad.js, recursos.js
assets/                     GLB, texturas y luz precalculada que usa el juego
blender/                    fuentes editables (.blend) y scripts que generan todo
vendor/                     Three.js 0.188 incluido, sin depender de internet
```

## Rehacer los modelos en Blender

`blender/heroe.blend` y `blender/plaza.blend` se abren directamente. Para regenerar desde cero (Blender 5.x):

```bash
pip install bpy pillow scipy          # Blender como módulo de Python
cd herramientas && npm install # compresor de GLB
cd ../blender && ./construir.sh       # o:  ./construir.sh heroe  /  ./construir.sh plaza  /  ./construir.sh mundo  /  ./construir.sh fracturas
```

Con Blender de escritorio: `blender -b -P 01_heroe.py`, luego 02 y 03 en orden (instalar antes `pillow` y `scipy` en su Python).
Si retocas `heroe.blend` a mano, exporta a GLB con las pistas NLA y pásalo por `herramientas/comprimir.mjs`.

| Script | Qué hace |
|---|---|
| `00_extraer_base.py` | Complexión del cuerpo. Solo si quieres cambiarla |
| `cabeza.py` | Rostro (párpados, pestañas, cejas, boca, dientes, orejas), expresiones y pelo por mechones. Lo usa `01_heroe.py` |
| `01_heroe.py` | Cuerpo, guantes, ropa (pantalón con simulación de tela), rodilleras, botas, pesos |
| `02_pintar.py` | UV, atlas de color único (piel, ojos, pelo, ropa), oclusión. `RAPIDO=1` para iterar |
| `poses.py` | Todas las animaciones, por poses y huellas. Lo usan `03` y `08` |
| `03_animar_exportar.py` | Esqueleto, animaciones, GLB |
| `04_texturas.py` | Piedra, ladrillo, tejas, hojas, letreros, cielo |
| `05_plaza.py` | Ciudad, piezas repetidas, horneado de luz, objetos rompibles. Unos 7 minutos con 4 núcleos; `--rapido` para iterar en 1 |
| `06_efectos.py` | Humo y grietas |
| `07_reexportar_plaza.py` | Exporta la plaza desde el .blend sin rehornear la luz (después, comprimir) |
| `09_modulos.py` | Más de cien módulos del mundo con niveles de detalle y choques. Acepta nombres de paquete (`09_modulos.py centro casas`) |
| `10_texturas_mundo.py` | Texturas por capas y detalle del terreno |
| `11_mundo.py` | Relieve, carreteras, manzanas, vegetación y sectores. `--vista` dibuja `datos/vista.png` |
| `12_fracturas.py` | Versión fracturada de cada módulo, de la plaza y del pavimento. Acepta nombres de tipo (`12_fracturas.py casa_a plaza_4`). Repetir tras cambiar `05`, `09` u `11` y comprimir (`construir.sh fracturas`) |

Los `modulos_*.blend` se abren directamente. Tras `09`, hay que comprimir los GLB (lo hace `construir.sh mundo`).

## Animaciones

Reposo, caminar, trotar, correr, girar (izq./der.), frenar (izq./der.), salto (preparar, subir, caer, aterrizar), tres golpes (`golpe`, `golpe_izq`, `golpe_alto`), ráfaga en bucle (`rafaga`), golpe final (`golpe_serio`) y superfuerza: carrera extrema, derrape y salto gigante (preparar, subir, caer, aterrizar). Están en `heroe.blend` como pistas NLA y en `heroe.glb`.

Para cambiarlas sin rehacer el modelo, edita `blender/poses.py` y ejecuta:

```bash
cd blender && python3 08_movimiento.py        # o: blender -b -P 08_movimiento.py
cd ../herramientas && node comprimir.mjs ../assets/heroe.glb /tmp/heroe.glb && mv /tmp/heroe.glb ../assets/heroe.glb
```

`08_movimiento.py` reescribe todas las pistas de `heroe.blend`, golpes incluidos. La salida y el impacto de cada golpe están también en `GOLPES` (`src/heroe.js`): de ahí salen la estela, el destello, la onda, el sonido y la pausa. Si cambian las zancadas que imprime, la velocidad de carrera o la frenada, copia los valores en `src/movimiento.js`: de ahí sale que los pies no resbalen. Al publicar un `heroe.glb` nuevo, sube el número `?v=` en `src/recursos.js`.

## Personaje

- `heroe.glb`: dos mallas (`cuerpo` y `cara`), un atlas de 2048 px, 60 huesos (incluye los cinco dedos de cada mano, coleta y faja) y unos 53 000 triángulos.
- Las expresiones son *shape keys* de Blender / *morph targets* del GLB en la malla `cara`: `parpadeo`, `enojo`, `dientes`, `grito`. Se combinan entre sí.
- El sombreado (luz, penumbra, sombra profunda, contorno, brillo del pelo) se calcula en `src/materiales.js`; no depende de materiales de Blender.

## Ciudad

- `plaza.glb` contiene `suelo`, `edificios` y `hojas` (con luz horneada) y los prototipos `p_*`, que se repiten según la lista `instancias` de `plaza.json`. Los que terminan en `_l` son la versión ligera para lejos.
- `luz_suelo.webp` y `luz_edificios.webp`: rojo = sol directo, verde = oclusión y contacto, azul = rebote.
- Para añadir un edificio, una línea `edificio((x, y), ángulo, ancho, fondo, pisos, color, ...)` en `05_plaza.py`; para mobiliario, `farola`, `banco`, `papelera` o `arbol_acera`. Las colisiones salen solas de ahí.
- El color final, la bruma y el cielo se calculan en `src/materiales.js`: los materiales de Blender no se exportan, solo su nombre.

## Créditos

- Anatomía base (torso, brazos y manos) y pesos iniciales: MakeHuman / MPFB2, recursos CC0. Cabeza, rostro, pelo, ropa, animaciones y escenario son propios.
- Three.js y meshoptimizer: licencia MIT.
