# Decisiones del proyecto

Registro de las decisiones que dan forma a la Agenda Personal. Cada una dice qué se decidió, por qué y qué consecuencia tiene.

## 1. Aplicación local con datos ficticios, sin Google
- **Decisión:** la agenda (tareas, eventos, gastos e ingresos) vive en archivos JSON de `data/`. No se conecta con Google Calendar, Tasks ni Sheets.
- **Por qué:** el proyecto del curso trabaja con datos ficticios y solo con la biblioteca estándar. Conectar cuentas reales exigiría permisos de Google más amplios, credenciales y dependencias externas.
- **Consecuencia:** los eventos y tareas no se sincronizan con el calendario personal. La integración con Google existe en `agenda-personal-s3/`, con permisos mínimos.

## 2. Solo biblioteca estándar
- **Decisión:** ni la aplicación ni las pruebas usan paquetes externos; la web usa `http.server` y una sola página HTML y JS sin librerías.
- **Por qué:** se instala y se prueba sin `pip install`, y no hay dependencias que auditar.
- **Consecuencia:** el servidor web es sencillo: de un solo hilo y sin plantillas.

## 3. Interfaz web solo en 127.0.0.1 y de un solo hilo
- **Decisión:** `python -m agenda_personal.web` escucha solo en `127.0.0.1:8000`. Además:
  - rechaza un `Host` ajeno (403), los POST y PUT sin `application/json` (415) y los cuerpos de más de 64 KB (413);
  - no envía cabeceras CORS;
  - la CSP solo permite el script propio de la página, por su hash.
- **Por qué:** cualquier web abierta en el navegador puede intentar llamar a `localhost`. Con estas comprobaciones no puede leer ni modificar la agenda.
- **Consecuencia:** como el servidor es de un solo hilo, dos peticiones nunca reescriben el mismo JSON a la vez. Cada conexión tiene un tiempo máximo de 10 s, y el cuerpo que una petición no llega a leer se descarta antes de cerrar. Sin ese descarte, Windows corta la respuesta: fue un fallo intermitente real, detectado por `verificar_entrega.py`.

## 4. Dinero en céntimos y dólares con tipo de cambio manual
- **Decisión:**
  - los montos se guardan como enteros en céntimos;
  - un movimiento en dólares guarda el monto original, el tipo de cambio que escribe el usuario (entero en diezmilésimas) y el monto convertido a soles, redondeado al céntimo;
  - los resúmenes suman siempre en soles.
- **Por qué:** se evitan los errores de la coma flotante. Con el tipo de cambio manual no hace falta conexión a internet, y queda registrado el valor que se usó.
- **Consecuencia:** `storage` comprueba al cargar que la conversión cuadre, así que un archivo alterado a mano se detecta.

## 5. Validación estricta al cargar los JSON
- **Decisión:** `storage.cargar_*` valida al leer:
  - el tipo y el formato de cada campo;
  - que no haya ids repetidos;
  - el tamaño máximo del archivo (5 MB);
  - las relaciones: subtareas con su tarea principal y la conversión de las monedas.
  Los campos nuevos tienen valor por defecto.
- **Por qué:** los archivos se pueden editar a mano. Es mejor fallar con un mensaje claro que mostrar datos falsos o un traceback.
- **Consecuencia:** cada campo nuevo necesita su comprobación en `storage.py`.

## 6. Subtareas de un solo nivel; cancelar no es eliminar
- **Decisión:**
  - una subtarea no puede tener subtareas propias;
  - una tarea principal no se completa mientras tenga subtareas pendientes;
  - un evento cancelado sigue en la agenda, marcado y reactivable;
  - eliminar sí lo quita.
- **Por qué:** así lo pidió el usuario, y es más fácil de entender y de validar.

## 7. Reglas de clasificación como fuente única dentro del repositorio
- **Decisión:** `docs/REGLAS_CLASIFICACION.md` es una copia de `material-alumno/REGLAS_CLASIFICACION.md` y es la única fuente que usan `scripts/clasificar.sh` y el subagente `clasificador-tareas`.
- **Por qué:** la carpeta `material-alumno/` está fuera del repositorio, y CI la necesita.
- **Consecuencia:** si el docente cambia las reglas, hay que volver a copiarlas. Los valores permitidos se repiten en `clasificacion.py`, `scripts/clasificacion_schema.json` y `tareas.py`.

## 8. Clasificación con Claude acotada y manual
- **Decisión:** `scripts/clasificar.sh` llama a `claude -p` con:
  - la salida forzada a un esquema JSON (`--json-schema`);
  - topes de turnos (`--max-turns`, 3) y de gasto (`--max-budget-usd`, 0.50);
  - sin herramientas que escriban ni salgan a la red.
  El workflow `clasificacion.yml` solo se lanza a mano.
- **Por qué:** cada ejecución cuesta dinero; una ejecución automática en cada push gastaría sin necesidad.
- **Consecuencia:** CI ejecuta las pruebas en cada push. La clasificación se ejecuta solo cuando alguien la lanza.

## 9. Configuración de Claude Code del proyecto
- **Decisión:**
  - `permissions.defaultMode` es `default`, así que Claude pide permiso para lo no autorizado;
  - `deny` protege `.env` e impide comandos destructivos y descargas;
  - `ask` cubre commits, pushes, workflows, la clasificación (que cuesta dinero) y los datos de demostración;
  - el hook `guard.py` aplica las mismas protecciones como código, también para PowerShell.
- **Por qué:** las reglas de `CLAUDE.md` son orientaciones; los permisos y el hook se cumplen siempre.

## 10. Defectos sembrados del curso
- **Decisión:** los defectos intencionales, como la clasificación por subcadenas ("Preparar" contiene "reparar" y acaba en *hogar*), no se corrigen de paso: se informan y se corrigen solo si se pide.
