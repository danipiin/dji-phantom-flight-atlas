# Registro de cambios

## [Sin publicar]

- Prototipo de lectura DAT en el navegador, separado del extractor habitual y sin escritura en el USB.
- Selector experimental de permiso Web Serial para DJI Controller; separado del acceso a registros.

- Resumen local por vuelo con duración, distancia GPS, altura máxima y exportación CSV sin coordenadas.

## [0.1.0] - 2026-12-18

Primera versión pública de Phantom Flight Atlas para DJI Phantom 3 Professional.

### Añadido
- Vista inicial de todos los vuelos, cada uno con su color y una casilla marcada por defecto.
- Enlaces punteados y opcionales entre vuelos consecutivos separados por hasta 100 m; la exportación solo incluye trayectorias registradas.
- Lectura del DAT más reciente al más antiguo, reanudación que prioriza los registros nuevos, y progreso del registro actual y del conjunto.
- Mapa de fondo local o vista aérea opcional del IGN, fichas de telemetría y exportación CSV/GeoJSON.
- Demo con tres vuelos simulados, sin conexión al dron ni acceso a registros locales.
- Pruebas automáticas en Python 3.11 y 3.14 y revisión semanal de dependencias de GitHub Actions.
