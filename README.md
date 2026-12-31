# Claude + Codex + Antigravity

**Para quienes usan [Claude Code](https://claude.com/claude-code) y además tienen Codex, Antigravity o los dos.** Muchas veces esos programas ya vienen incluidos en algo que pagás, como ChatGPT o Google Workspace, y quedan sin usar. Acá está cómo ponerlos a trabajar para Claude.

La idea: **Claude Code dirige**, y **Codex** (OpenAI) y **Antigravity** (Gemini, de Google) programan y revisan. Vos le seguís hablando solo a Claude.

## ¿Cuál es tu caso?

| Tenés | Quién programa lo largo | Quién revisa | Qué instalar |
|---|---|---|---|
| **Claude + Codex + Antigravity** | Codex, y Gemini toma la posta si se queda sin cuota | Codex las specs, Gemini el diff final | [Pasos 1, 2 y 3](#instalación) |
| **Claude + Codex** | Codex | Codex lo que escribe Claude; Claude lo que escribe Codex | [Pasos 1 y 3](#instalación) |
| **Claude + Antigravity** | Gemini, en partes acotadas; Claude el resto | Gemini lo que escribe Claude; Claude lo que escribe Gemini | [Pasos 2 y 3](#instalación) |

Es la misma instalación para los tres casos: la skill usa lo que encuentra en tu computadora. Si mañana sumás el que te falta, lo instalás y listo.

**No es para vos** si no usás Claude Code: acá siempre dirige Claude.

```text
                    vos
                     │
                Claude Code          entiende, decide, reparte y verifica
                 ┌───┴───┐
              Codex   Antigravity    programan y revisan
                 └───┬───┘
                tu repo git
```

## Qué ganás

- **Más capacidad.** El trabajo largo gasta la cuota de Codex o de Antigravity, y no la de Claude.
- **Otra mirada.** Un modelo distinto puede ver errores que el primero dejó pasar.
- **Relevo.** Si un ayudante se queda sin cuota, sigue el otro o termina Claude.

Lo que no cambia: los ayudantes también se equivocan. Por eso Claude revisa el diff y corre las pruebas antes de dar algo por bueno.

## Qué necesitás

| Programa | Para qué | Cuenta |
|---|---|---|
| [Claude Code](https://claude.com/claude-code) | Dirigir | Un plan de Claude que lo incluya |
| [Codex CLI](https://github.com/openai/codex) | Programar y revisar | ChatGPT Plus, Pro, Business, Edu o Enterprise |
| [Antigravity CLI](https://antigravity.google/product/antigravity-cli) (`agy`) | Programar y revisar | Una cuenta de Google con acceso a Antigravity; algunos planes de Workspace lo incluyen |
| Python 3.9 o superior y Git | Correr el script | — |

Claude Code es obligatorio. De los otros dos alcanza con uno. Los planes y los límites cambian seguido: miralos en la página de cada servicio.

## Instalación

### 1. Codex

Si no tenés Codex, salteá este paso. Si en Mac ya tenés la app de ChatGPT con Codex, tampoco hace falta instalarlo: el script lo encuentra ahí. Si te dice que falta iniciar sesión, iniciala en la app.

En macOS, con [Homebrew](https://brew.sh):

```bash
brew install --cask codex
```

O con npm:

```bash
npm install -g @openai/codex
```

Después iniciá sesión con tu cuenta de ChatGPT:

```bash
codex login
```

### 2. Antigravity

Si no tenés Antigravity, salteá este paso.

En macOS:

```bash
brew install --cask antigravity-cli
```

En otros sistemas, desde la [página de descarga](https://antigravity.google/download). Después iniciá sesión con tu cuenta de Google:

```bash
agy login
```

Comprobá que entraste bien. El primer comando muestra tu cuota y el segundo, los modelos que tenés:

```bash
agy usage
```

```bash
agy models
```

**Si tu cuenta es de Google Workspace:**

- Entrá con la cuenta del trabajo, no con tu Gmail personal. Si te pide elegir plan, elegí el de la organización.
- Si entraste con la cuenta equivocada, corré `agy logout` y después `agy login`.
- Usá el CLI o la app Antigravity. La app llamada Antigravity IDE [solo acepta cuentas personales](https://antigravity.google/docs/workspace/).
- Si no aparece ningún plan, quien administra el Workspace tiene que [revisar el acceso](https://knowledge.workspace.google.com/p/agy-admin).
- Cada persona usa su propia cuenta y tiene su propia cuota.

### 3. La skill

Dentro de Claude Code:

```text
/plugin marketplace add matecocidocontortafritas/claude-codex-antigravity
```

```text
/plugin install equipo-ia@claude-codex-antigravity
```

Abrí una sesión nueva para que la tome.

**Si usás más de una computadora**, poné esto en el `~/.claude/settings.json` de cada una, junto con lo que ya tengas. Con `autoUpdate`, las versiones nuevas llegan solas:

```json
{
  "extraKnownMarketplaces": {
    "claude-codex-antigravity": {
      "source": { "source": "github", "repo": "matecocidocontortafritas/claude-codex-antigravity" },
      "autoUpdate": true
    }
  },
  "enabledPlugins": {
    "equipo-ia@claude-codex-antigravity": true
  }
}
```

La sesión de Codex y la de Antigravity se inician una vez por computadora.

### 4. El reparto por omisión (opcional)

Con la skill instalada, Claude ayuda cuando se lo pedís o cuando ve que la tarea lo amerita. Si querés que reparta siempre, copiá el contenido de [reglas/equipo.md](reglas/equipo.md) en tu `~/.claude/CLAUDE.md` (todos tus proyectos) o en el `CLAUDE.md` de un proyecto.

Leelo antes: autoriza a gastar toda la cuota incluida sin preguntar. Si preferís guardar una parte, cambiá esa línea.

### 5. Probalo

Pedile a Claude Code:

> ¿Cuánta cuota me queda en Codex y en Gemini?

Si responde con el porcentaje de los que tenés, está listo. Del que no tengas va a decir que no lo encontró: es lo esperado.

Si te pide permiso para correr el script de la skill, aprobalo. Si no encuentra la skill, cerrá esa sesión y abrí otra.

## Ver el consumo de un vistazo

Si querés tener a la vista cuánto te queda de Claude, Codex y Antigravity, sin preguntarle a Claude, está [**Medidor IA**](https://github.com/matecocidocontortafritas/medidor-ia): un widget de escritorio para Mac y Windows, gratis y de código abierto.

[![Medidor IA: una barra de uso por cada límite de Claude, Codex y Antigravity](https://raw.githubusercontent.com/matecocidocontortafritas/medidor-ia/main/docs/widget-claro.png)](https://github.com/matecocidocontortafritas/medidor-ia)

Es opcional: este esquema consulta la cuota por su cuenta. La instalación está explicada en ese repo.

## Cómo se usa

Le hablás a Claude como siempre. Cambiá «Codex» por «Gemini» según lo que tengas:

| Querés | Decile a Claude |
|---|---|
| Una segunda opinión | «Que Codex revise este plan y contame qué hallazgos se sostienen» |
| Revisar código | «Pasale el diff a Gemini y verificá lo que encuentre» |
| Delegar | «Armá el pedido, que lo programe Codex, y después revisá el diff y corré los tests» |
| Ver cuánto queda | «¿Cuánta cuota me queda?» |

**Empezá por las revisiones.** Son lo más seguro, porque el agente lee sin modificar archivos. Cuando le tomes confianza, pasá a delegar. Para eso el proyecto tiene que estar en Git y sin cambios pendientes: así se ve qué tocó el agente y se puede volver atrás.

### En qué conviene gastar la cuota

| Usalos para | Evitalos para |
|---|---|
| Revisar cambios que tocan plata, stock o datos de clientes, sin pasarles esos datos | Preguntas rápidas |
| Revisar un plan antes de ejecutarlo | Cambios de una línea |
| Programar tareas bien definidas | Pedidos vagos o proyectos completos de una sola vez |

La cuota de Antigravity incluida en Workspace es semanal y Google no publica cuánto es. Como referencia, en nuestras pruebas un pedido mínimo gastó cerca del 1 % de la semana, y revisar un repo chico, bastante más. Un pedido corto y concreto rinde más.

### Quién hace qué, con los tres

| Tarea | Programa | Revisa |
|---|---|---|
| Chica | Claude | Claude corre las pruebas |
| Larga, de bajo riesgo | Codex | Claude |
| Riesgosa (dinero, datos de clientes, producción, APIs externas) | Codex o Claude | Codex la spec, Gemini el diff final, Claude verifica |
| Codex sin cuota | Gemini, en partes acotadas; después Claude | Claude |

| | Conviene darle | Conviene no darle |
|---|---|---|
| **Claude** | Decisiones, conectores, navegador, producción, verificación final | Trabajo largo y mecánico |
| **Codex** | Programación larga, refactors, tests, migraciones, revisión | Lo que necesita tus conectores de Claude |
| **Gemini** | Piezas acotadas, tests, revisión independiente | Tareas con red o dependencias nuevas; cambios enormes en un solo pedido |

### Con uno solo

| | Claude + Codex | Claude + Antigravity |
|---|---|---|
| Tarea chica | Claude | Claude |
| Tarea larga | Codex programa, Claude revisa y prueba | Se divide en partes; Gemini hace las acotadas y Claude el resto |
| Tarea riesgosa | Claude escribe la spec, Codex la revisa. Programa uno y revisa el otro | Igual, con Gemini en el lugar de Codex |
| Se terminó la cuota | Sigue Claude | Sigue Claude |

La regla de fondo es la misma en todos los casos: **quien programa no es el único que revisa**.

Este reparto sale de nuestro uso, no de una comparación medida. Ajustalo a tu experiencia.

### Un ejemplo de tarea riesgosa, con los tres

1. Claude investiga y escribe la spec.
2. Codex la revisa. Claude comprueba cada hallazgo y corrige.
3. Claude hace un commit y le encarga la programación a Codex.
4. Claude mira el diff y corre las pruebas.
5. Gemini revisa el diff final.
6. Claude te cuenta qué se hizo, qué se probó y qué falta. Publicar lo decidís vos.

## Cómo funciona por dentro

La skill le explica a Claude cuándo delegar. El trabajo lo hace un solo archivo, [puente.py](plugins/equipo-ia/skills/equipo-ia/scripts/puente.py), que llama a los programas oficiales `codex` y `agy`:

```bash
python3 puente.py cuota
```

```bash
python3 puente.py revisar codex --pedido pedido.md --cd ~/mi-proyecto
```

```bash
python3 puente.py hacer gemini --pedido pedido.md --cd ~/mi-proyecto
```

| Modo | Codex | Gemini |
|---|---|---|
| `revisar` | Sandbox `read-only` | Modo `plan` con sandbox |
| `hacer` | Sandbox `workspace-write` | Modo `accept-edits`; corre comandos sin preguntar, pero solo dentro del sandbox |

Cuidados que toma el script:

- **`hacer` exige un repo git con al menos un commit y sin cambios pendientes**, así lo que hizo el agente queda separado de lo tuyo.
- **Compara el repo antes y después**, también en `revisar`. Si algo cambió, lo informa. No mira los archivos ignorados por git ni lo que hay dentro de `.git`. Si la carpeta no es un repo con commits, informa `null`.
- **Muestra los avisos de `agy`**, que puede terminar «bien» aunque le hayan negado acciones.
- **No arranca sin cuota.** Con `--tope 70` guardás el 30 %. Si no logra averiguar la cuota, sigue igual.

Cada corrida deja un registro completo en la carpeta temporal del sistema; la ruta sale en `log`.

Opciones: `--modelo`, `--esfuerzo`, `--tope` y `--timeout`. Sin `--modelo`, usa el que tengas configurado en cada programa.

## Seguridad y términos de uso

- **Lo que mandás sale de tu computadora** hacia OpenAI o Google. No incluyas secretos ni datos de clientes. Ojo: los agentes pueden leer los archivos del proyecto, así que tampoco dejes ahí claves en texto plano.
- **El sandbox reduce el riesgo, no lo elimina.** Trabajá con git y revisá el diff.
- **Usá los programas oficiales, con tu propia cuenta.** Al 31 de diciembre de 2026, los [términos de Antigravity](https://antigravity.google/terms) permiten llamar a su CLI sin modificar desde otra herramienta. Prohíben sacar sus tokens para usarlos en otro lado y compartir o juntar los accesos individuales de varias personas. Leelos antes de usarlo: pueden cambiar.
- **No compra nada.** Si se termina la cuota incluida, pasa al siguiente agente. Si activaste créditos o uso extra en alguno de los servicios, esa configuración la maneja cada servicio.

## Problemas comunes

| Qué ves | Qué hacer |
|---|---|
| «No encontré `codex`» o «`agy`» | Instalalo y abrí una terminal nueva |
| «Falta iniciar sesión» | Corré `codex login` o `agy login` |
| «`hacer` necesita un repo git…» | Hacé un commit o guardá tus cambios antes |
| Claude no encuentra la skill | Abrí una sesión nueva; si sigue, repetí el paso 3 |
| Se terminó la cuota | Seguí con Claude hasta que se renueve; `cuota` muestra la fecha |
| La cuota aparece como `null` | El programa cambió o no respondió; actualizalo. No impide trabajar |
| Gemini responde a medias | Mirá `avisos` y el `log`: suele ser un comando que el sandbox negó |
| El modelo no existe | Sacá `--modelo`, o elegí uno que aparezca en `agy models` o en `/model` dentro de Codex |

## Probado con

macOS, Codex CLI 0.180.0-alpha.5.1, Antigravity CLI 1.6.6 y Python 3.15. En Linux y Windows no lo probamos.

La cuota de Codex se consulta con `codex app-server`, que OpenAI marca como experimental: puede cambiar entre versiones.

Las pruebas usan versiones simuladas de los dos programas, así que no gastan cuota:

```bash
python3 -m unittest discover tests
```

## Documentación oficial

- [Claude Code: instalar plugins](https://code.claude.com/docs/en/plugins/install)
- [Codex CLI](https://developers.openai.com/codex/cli)
- [Antigravity con cuentas de Workspace](https://antigravity.google/docs/workspace/)
- [Antigravity: administración, cuota y privacidad](https://knowledge.workspace.google.com/p/agy-admin)
- [Antigravity CLI desde scripts](https://antigravity.google/docs/cli/headless/)

## Licencia

[MIT](LICENSE). Proyecto independiente, sin relación con Anthropic, OpenAI ni Google.
