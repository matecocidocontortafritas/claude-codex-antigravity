---
name: equipo-ia
description: "Repartir trabajo entre Claude Code, Codex (OpenAI) y Gemini (Google Antigravity CLI, `agy`). Claude dirige; los otros programan tareas largas o revisan un plan, una spec o un diff. Usala cuando la persona nombre codex, gemini, antigravity o agy, pida una segunda opinión o una revisión cruzada, quiera saber cuánta cuota queda, o cuando una tarea de programación sea larga o toque dinero, datos de clientes, producción o APIs externas."
---

# Equipo de IA: Claude dirige, Codex y Gemini ayudan

Claude entiende el pedido, decide, usa los conectores y verifica. Codex y Gemini aportan mano de obra y otra mirada.

Script: `scripts/puente.py`, dentro de la carpeta de esta skill. Abajo, `<skill>` es esa carpeta.

## A quién darle qué

| Tarea | Programa | Revisa |
|---|---|---|
| Chica | Claude | Claude corre las pruebas |
| Larga, de bajo riesgo | Codex | Claude |
| Riesgosa (dinero, datos de clientes, producción, APIs externas) | Codex o Claude | Codex la spec, Gemini el diff final, Claude verifica |
| Codex sin cuota | Gemini, en partes acotadas; después Claude | Claude |

- **Codex:** programación larga, refactors, tests, migraciones, depurar con terminal, revisar specs y diffs.
- **Gemini:** piezas acotadas con un criterio de terminado claro, tests y revisión independiente. No: tareas que necesiten
  red o instalar dependencias, ni cambios grandes de muchos archivos en un solo pedido.
- **Claude:** decidir la arquitectura, conectores, navegador, datos reales, producción y la verificación final. Tampoco
  delegues lo que cuesta más explicar que hacer.
- Si la persona nombra uno, usá ese.

La tabla supone que están los tres. Corré `cuota` para saber cuáles hay:

- **Solo Codex:** programa lo largo y revisa lo que escribe Claude. Lo que programa Codex lo revisa Claude.
- **Solo Gemini:** programa las piezas acotadas y revisa lo que escribe Claude. Dividí las tareas largas; lo que no se pueda
  dividir lo hace Claude. Lo que programa Gemini lo revisa Claude.
- No le insistas a la persona para que instale el que le falta.

## Revisar

1. Escribí el pedido en un archivo temporal, a partir de `plantillas/pedido-revisar.md`. Si es un diff, pegalo entero:
   Gemini no puede correr `git` en este modo.
2. `python3 <skill>/scripts/puente.py revisar codex --pedido <archivo> --cd <proyecto>` (o `revisar gemini`).
3. Verificá cada hallazgo contra el código y contale a la persona cuáles se sostienen y cuáles no.

## Hacer

1. Escribí un pedido que se entienda solo, a partir de `plantillas/pedido-hacer.md`. El otro agente no ve esta charla.
2. El proyecto tiene que ser un repo git con al menos un commit y sin cambios pendientes; si no, el script no arranca.
3. `python3 <skill>/scripts/puente.py hacer codex --pedido <archivo> --cd <proyecto>` (o `hacer gemini`). Corrélo en segundo
   plano si puede tardar más de dos minutos.
4. Leé `avisos`, revisá `git status` y `git diff`, y corré las pruebas. Recién ahí dalo por bueno.

## Cuota

`python3 <skill>/scripts/puente.py cuota` muestra lo usado por cada uno. Si la persona quiere verlo siempre en
pantalla, existe el widget [Medidor IA](https://github.com/matecocidocontortafritas/medidor-ia). Por omisión se usa toda la cuota incluida: primero
Codex, después Gemini, y Claude termina. Con `--tope 70` el agente no arranca si ya gastó el 70 %.

Si uno se corta a mitad de una tarea: revisá lo que dejó, probalo, hacé un commit en la rama de trabajo si la persona ya
autorizó commits, y escribí un pedido nuevo con lo hecho y lo que falta.

## Leer el resultado

| Código | Qué pasó | Qué hacer |
|---|---|---|
| 0 | Terminó | Verificar igual |
| 1 | Falló o no respondió (`rc_cli` trae el código original) | Leer `avisos` y el `log`; no reintentar a ciegas |
| 3 | Sin cuota | Pasar al siguiente agente y avisar |
| 4 | Sin sesión | Pedirle a la persona que inicie sesión |
| 5 | Repo con cambios | Resolver esos cambios antes |
| 124 | Se pasó del tiempo | Mirar qué dejó hecho |
| 127 | CLI no instalado | Seguir con lo que haya y avisar |

Si `revisar` devuelve `"cambio_el_repo": true`, algo escribió durante la revisión: mirá el diff y avisá.

## Reglas

- Nunca mandes secretos, `.env`, tokens ni datos de clientes en un pedido.
- Nunca uses los modos que apagan el sandbox o los permisos (`danger-full-access`, `--dangerously-*`).
- Nunca dos agentes escribiendo a la vez en la misma carpeta.
- Usá siempre los CLI oficiales, con la cuenta de cada persona. No extraigas sus tokens ni rotes cuentas para sumar cuota.
- Delegar no reemplaza el permiso de la persona para publicar, gastar, borrar o tocar datos de clientes.
- No descartes cambios (`git restore`, `git reset`) sin su OK.
