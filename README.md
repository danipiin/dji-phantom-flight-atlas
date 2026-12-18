# Phantom Flight Atlas

**Del registro de vuelo al mapa.** Lee los archivos del DJI Phantom 3 Professional y explora la ruta y la telemetría en tu navegador, sin subir el vuelo completo a ningún servidor.

**DJI Phantom 3 Professional** · **Linux** · **Python 3**

[Probar sin dron](#probar-sin-dron) · [Inicio rápido](#inicio-rápido) · [Explorar un vuelo](#explorar-un-vuelo) · [Cambios](CHANGELOG.md) · [Privacidad](#privacidad-y-alcance)

![Visor de Phantom Flight Atlas: una ruta de demostración sobre fotografía aérea, con la lista de vuelos y la tabla GPS al lado](docs/visor-demo.jpg)

*Demostración con datos simulados. Fondo: obra derivada de [PNOA Máxima Actualidad · IGN/CNIG](https://pnoa.ign.es/pnoa-imagen/ortofotos-pnoa-maxima-actualidad) ([CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)).*

## Probar sin dron

```bash
python3 extraer.py --demo
```

Abre la URL que aparece en la terminal. Puedes recorrer tres rutas simuladas con las flechas y consultar GPS, movimiento, batería, mandos y eventos. Solo necesitas Python 3 y un navegador. La demo no monta ningún dispositivo, no lee archivos de vuelo y no modifica los registros guardados. La cuadrícula funciona sin Internet; solo el botón **Vista aérea** solicita imágenes al IGN.

## Inicio rápido

Necesitas **Linux de escritorio, Python 3, systemd de usuario y UDisks**. No hay paquetes de Python que instalar.

1. Con el dron en tierra y los motores parados, conecta el **micro‑USB del chasis** al ordenador.
2. En **DJI GO → Ajustes del controlador de vuelo → Ajustes avanzados**, activa el modo de datos de vuelo. El ordenador debería detectar la unidad **DJI FLY LOG**.
3. Desde la carpeta del proyecto, ejecuta:

   ```bash
   bash iniciar.sh
   ```

El mapa se abre en Brave si está instalado; si no, en el navegador predeterminado. Deja el dron conectado: las rutas aparecen mientras se lee el GPS, y la telemetría se añade en una segunda pasada. Verás dos barras: el archivo que está leyendo en ese momento y el total de la extracción GPS por tamaño, con el número de registros procesados. Se lee primero el DAT con número más alto, luego el inmediatamente anterior, y así sucesivamente.

## Explorar un vuelo

| Para… | Usa… |
| :--- | :--- |
| Pasar entre los diez vuelos más recientes | <kbd>←</kbd> y <kbd>→</kbd>, en el visor o en el teclado |
| Comparar todos los vuelos | **Todos los vuelos** muestra cada ruta con su color y todas las casillas marcadas de entrada. Desmarca las que quieras ocultar; **Últimos 10** vuelve a la vista corta |
| Abrir un vuelo concreto | La lista lateral: despliega un tramo para ver su ruta, coordenadas y gráficas |
| Ver el terreno bajo la ruta | **Vista aérea** del IGN para España, o la cuadrícula si no tienes conexión |
| Pausar o buscar vuelos nuevos | **Pausar** y **Reanudar**: primero se buscan novedades, se omiten los registros completos y después se sigue con lo pendiente |
| Llevarte los datos | Los CSV de coordenadas guardados en local o **Exportar vista** para descargar en GeoJSON las rutas que estás viendo |

Activa o desactiva **Enlazar cercanos** para ver una línea punteada cuando entre el final y el inicio de dos vuelos consecutivos haya hasta 100 m. Esa línea indica proximidad y no se incluye como trayectoria en el GeoJSON.

Las fichas muestran altura, movimiento, batería, mandos y eventos cuando el registro contiene esos datos. El mapa dibuja aproximadamente un punto por segundo y no rellena los huecos sin señal.

<details>
<summary><strong>¿Ya tienes una copia de los archivos DAT?</strong></summary>

```bash
python3 extraer.py --origen /ruta/a/los/DAT
```

Abre la URL que aparece en la terminal. Para añadir la telemetría de un archivo:

```bash
python3 telemetria.py --local /ruta/a/FLY123.DAT
```

</details>

## Comparar vuelos en una tabla

```bash
python3 resumen.py --estado estado.json --csv resumen-vuelos.csv
# Sin dron ni archivos personales:
python3 resumen.py --demo
```

El resumen incluye duración, distancia estimada entre muestras GPS, altura relativa máxima y número de puntos de cada tramo. No une saltos entre vuelos ni incluye coordenadas individuales en el CSV. El archivo, si ya existe, no se sobrescribe.

## Lectura en el navegador (experimental)

Como alternativa al visor principal, abre `experimental/navegador.html` desde una copia local del repositorio. No requiere Python ni servidor.

1. Pon el Phantom en modo de datos de vuelo. El sistema debe mostrar **DJI FLY LOG** como unidad.
2. Pulsa **Seleccionar carpeta** y concede acceso de lectura solo a esa unidad. Si Brave no permite elegir la raíz, usa **Elegir archivos DAT** y selecciónalos en la unidad.
3. Los archivos se leen del más reciente al más antiguo, y el mapa y las dos barras se actualizan durante la lectura.

Este modo no utiliza WebUSB: [la especificación protege las interfaces de almacenamiento masivo](https://wicg.github.io/webusb/#protected-interface-classes). Usa el selector de archivos o la [File System Access API](https://developer.chrome.com/docs/capabilities/web-apis/file-system-access). No modifica el USB ni la extracción habitual. Solo dibuja coordenadas GPS en una cuadrícula local; no restaura la selección tras cerrar la pestaña ni guarda telemetría.

### Permiso Web Serial (diagnóstico experimental)

En la misma página de pruebas, abre **Permiso Web Serial** y pulsa **Permitir puerto del Phantom**. Brave muestra su propio selector y solo se solicita el identificador USB `fff0:0008`, observado como puerto serie **DJI Controller** en modo USB normal. **Comprobar permisos** no solicita permisos nuevos ni abre el puerto.

No cambies de modo mientras el visor normal está leyendo. En modo de datos de vuelo, el Phantom presenta **DJI FLY LOG** como almacenamiento y no aparece en el selector serie. El diagnóstico no abre la transmisión ni usa un protocolo no documentado para extraer los DAT. La lectura de registros sigue siendo mediante el selector de archivos o el extractor habitual. Consulta la [documentación de Web Serial](https://developer.chrome.com/docs/capabilities/serial?hl=es).

## Privacidad y alcance

- **Los vuelos se procesan en tu equipo.** El visor escucha solo en `127.0.0.1`. No envía comandos al dron ni modifica sus archivos; intenta montar la unidad en solo lectura.
- **La vista aérea es opcional.** Al activarla, [PNOA / IGN](https://pnoa.ign.es/pnoa-imagen/visualizadores-y-servicios-web) recibe la zona que estás viendo, no tus archivos ni la trayectoria.
- **El [CSV de demostración](examples/demo-gps.csv) es sintético.** La captura y el CSV no contienen registros de vuelo reales.

Proyecto no oficial de DJI. La detección de tramos es aproximada y no se ha validado con todos los firmwares o modelos.
