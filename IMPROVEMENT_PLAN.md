# Plan de Mejoras Globales (SCCharacters)

Este documento describe el plan para implementar las mejoras sugeridas de arquitectura, calidad de código y automatización.

## 1. Integración Continua (CI/CD)
**Objetivo**: Automatizar pruebas y verficación de estilo en cada cambio.
- [x] Crear flujo de trabajo en `.github/workflows/main.yml`.
- [x] Configurar linter (`flake8`) y runner de tests (`pytest`).

## 2. Infraestructura de Estilo y Pruebas
**Objetivo**: Asegurar consistencia y prevenir errores.
- [x] Actualizar `requirements.txt` con dependencias de desarrollo (`pytest`, `pytest-qt`, `flake8`, `mypy`).
- [x] Crear configuración de `pytest.ini`.
- [x] Crear tests unitarios básicos para servicios críticos (`CharacterService`, controladores, conftest headless).

## 3. Refactorización de Arquitectura (MainWindow)
**Objetivo**: Reducir la complejidad de `MainWindow` delegando lógica a controladores.
- [x] Crear paquete `src/ui/controllers`.
- [x] Implementar `NavigationController` (Manejo de tabs y vistas).
- [x] Implementar `InstallationController` (Manejo de descarga, instalación y desinstalación).
- [x] Implementar `BackupController` (Manejo de importación y exportación de backups).
- [x] Implementar `DeploymentController` (Manejo de despliegue entre entornos PTU/LIVE y lanzamiento del juego).
- [x] Implementar `LoadoutController` (Manejo de despliegue de perfiles/colecciones como loadouts).
- [x] Refactorizar `MainWindow` para usar estos controladores en lugar de métodos monolíticos directos.

## 4. Mejoras de UI/UX
- [ ] Revisar y mejorar feedback asíncrono (asegurar que no haya operaciones bloqueantes en el hilo principal).
- [ ] Verificar navegación por teclado básica.

---
**Estado**: Refactorización de Controladores Completada
