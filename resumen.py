"""Summarize locally recorded tracks without exporting individual GPS points."""
import argparse
import csv
import json
import math
import os
import re
from pathlib import Path

FIELDS = ('tramo', 'duracion_s', 'distancia_gps_m', 'altura_relativa_max_m', 'puntos')
EARTH_RADIUS_M = 6_371_000


def number(value):
    try:
        return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)
    except OverflowError:
        return False


def coordinate(p):
    if (isinstance(p, (list, tuple)) and len(p) >= 2 and
            number(p[0]) and number(p[1]) and -90 <= p[0] <= 90 and -180 <= p[1] <= 180):
        return p[:2]
    return None


def distance_m(a, b):
    lat1, lon1 = map(math.radians, a)
    lat2, lon2 = map(math.radians, b)
    h = (math.sin((lat2 - lat1) / 2)**2
         + math.cos(lat1) * math.cos(lat2) * math.sin((lon2 - lon1) / 2)**2)
    return 2 * EARTH_RADIUS_M * math.asin(math.sqrt(min(1, max(0, h))))


def statistics(payload):
    if not isinstance(payload, dict) or not isinstance(payload.get('routes'), list):
        raise ValueError('El archivo no contiene un estado válido de Phantom Flight Atlas.')
    rows = []
    for i, route in enumerate(payload['routes'], start=1):
        if not isinstance(route, dict) or not isinstance(route.get('points'), list):
            raise ValueError(f'El tramo {i} no contiene puntos válidos.')
        last = None
        count = 0
        length = 0.0
        top = None
        for p in route['points']:
            cur = coordinate(p)
            if cur is not None:
                count += 1
                if last is not None:
                    length += distance_m(last, cur)
                if len(p) >= 3 and number(p[2]):
                    top = p[2] if top is None else max(top, p[2])
            # An absent point breaks continuity; never bridge over it.
            last = cur
        if not count:
            continue
        name = route.get('logs')
        name = ' '.join(name.split()) if isinstance(name, str) else ''
        if not re.fullmatch(r'FLY[0-9]+(?: / FLY[0-9]+)*', name, re.I):
            name = f'Tramo {i}'
        elapsed = route.get('seconds')
        rows.append({
            'tramo': name, 'duracion_s': elapsed if number(elapsed) and elapsed >= 0 else None,
            'distancia_gps_m': round(length, 1), 'altura_relativa_max_m': top, 'puntos': count,
        })
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group()
    source.add_argument('--estado', type=Path, help='Archivo estado.json guardado por el visor')
    source.add_argument('--demo', action='store_true', help='Calcula el resumen de los vuelos simulados')
    parser.add_argument('--csv', type=Path, help='Guarda una tabla sin coordenadas; no sobrescribe')
    args = parser.parse_args()
    try:
        if args.demo:
            from demo import fixtures
            payload, _ = fixtures()
        else:
            path = args.estado or Path(__file__).with_name('estado.json')
            payload = json.loads(path.read_text(encoding='utf-8'))
        rows = statistics(payload)
        if args.csv:
            flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL
            fd = os.open(args.csv, flags, 0o600)
            with os.fdopen(fd, 'w', encoding='utf-8', newline='') as stream:
                writer = csv.DictWriter(stream, fieldnames=FIELDS)
                writer.writeheader()
                writer.writerows(rows)
        if not rows:
            print('Todavía no hay trayectorias con puntos GPS que resumir.')
            return
        print(f"{'Registro':<23} {'Duración (s)':>12} {'Dist. GPS (m)':>14} {'Alt. máx. (m)':>14} {'Puntos':>7}")
        for row in rows:
            duration = row['duracion_s'] if row['duracion_s'] is not None else '—'
            top = row['altura_relativa_max_m']
            altitude = f'{top:.1f}' if top is not None else '—'
            print(f"{row['tramo']:<23} {str(duration):>12} {row['distancia_gps_m']:>14.1f} {altitude:>14} {row['puntos']:>7}")
        print('Distancia estimada entre muestras GPS; no incluye saltos entre tramos.')
    except (OSError, ValueError) as e:
        parser.exit(2, f'No se pudo generar el resumen: {e}\n')


if __name__ == '__main__':
    main()
