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
- [x] Revisar y mejorar feedback asíncrono (asegurar que no haya operaciones bloqueantes en el hilo principal).
  - Descarga de imágenes del changelog movida a `ImageEmbedWorker` (QThread) con caché por URL.
  - Verificado: no quedan `requests.*`/`time.sleep` bloqueantes en `src/ui` (las descargas del core ya usan workers o `Popen` no bloqueante).
- [ ] Verificar navegación por teclado básica.

## 5. Robustez y Calidad (sesión 2026-12)
- [x] `ConfigManager`: escritura atómica (temp + `os.replace`), UTF-8 explícito, merge con defaults, fallback si `game_path` es null y comprobación real de escritura (os.access no es fiable en Windows).
- [x] Tests herméticos (no dependen de la instalación de Star Citizen del host) y cobertura de corrupción de config, JSON no-dict y roundtrip non-ASCII.
- [x] Qt WebEngine: `Qt.AA_ShareOpenGLContexts` antes de crear `QApplication` (main y tests) y teardown determinista de widgets en tests (eliminaba crashes intermitentes de acceso a memoria).
- [x] Eliminados todos los `except:` desnudos en `src/` (cazan ahora errores concretos y los relevantes se registran en el log).

---
**Estado**: Refactorización de Controladores Completada
