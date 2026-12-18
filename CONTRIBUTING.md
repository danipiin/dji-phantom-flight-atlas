# Cambios y pruebas

El repositorio público es la copia de trabajo. No añadas archivos DAT de vuelo, coordenadas reales, rutas del equipo ni credenciales.

Para probar un cambio en local:

```bash
bash -n iniciar.sh
python3 -m unittest discover -s . -p 'prueba*.py' -v
```

- Las PR dirigidas a `main` se prueban en Python 3.11 y 3.14 en GitHub Actions, con permisos de solo lectura y sin credenciales persistentes.
- Dependabot comprueba semanalmente si hay actualizaciones de GitHub Actions y, si las encuentra, abre un máximo de dos PR en paralelo.
- Para una mejora funcional, abre una PR pequeña, añade una prueba o un procedimiento de verificación y describe qué cambia. Las mejoras automáticas solo se fusionan con ambas pruebas en verde, si no hay conflictos ni ha cambiado la versión revisada. Un fallo deja la PR abierta.
- No hace falta contratar Copilot para las comprobaciones. Se ejecutan en los ejecutores estándar de GitHub del repositorio público.
- Añade una nota al apartado **Sin publicar** de `CHANGELOG.md` en cada PR con cambios visibles. Al etiquetar una versión, mueve las notas a su apartado numerado y publícalas también en la ficha de GitHub Releases.
